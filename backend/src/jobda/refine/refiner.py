import re
from datetime import date
from typing import TYPE_CHECKING

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from jobda.db.models import Job, ParsedPosting, PipelineRun, RawPosting
from jobda.llm.base import LLMClient, LLMError, LLMRefusal, LLMResult, T, TextSink, structured_streaming
from jobda.refine.openai_schema import JobPostingLLM, to_domain
from jobda.refine.prompts import SYSTEM_BASELINE, SYSTEM_V1, build_user_prompt
from jobda.refine.regions import RegionNormalizer
from jobda.refine.schema import JobPosting

if TYPE_CHECKING:
    from jobda.pipeline.runner import Deps, StepResult


class _TrackedClient:
    def __init__(self, llm: LLMClient):
        self.llm, self.cost, self.latency, self.model = llm, 0.0, 0, ""

    def structured(self, system: str, user: str, schema: type[T]) -> LLMResult[T]:
        result = self.llm.structured(system, user, schema)
        self.cost += result.cost_usd
        self.latency += result.latency_ms
        self.model = result.model
        return result

    def structured_stream(
        self, system: str, user: str, schema: type[T], field: str, on_text: TextSink
    ) -> LLMResult[T]:
        result = structured_streaming(self.llm, system, user, schema, field, on_text)
        self.cost += result.cost_usd
        self.latency += result.latency_ms
        self.model = result.model
        return result


def refine_one(
    llm: LLMClient, parsed: ParsedPosting, version: str = "v1", max_retries: int = 2
) -> tuple[JobPosting, float]:
    user = build_user_prompt(parsed.fields, parsed.text_from_ocr)
    cost = 0.0
    for attempt in range(max_retries + 1):
        try:
            result = llm.structured(
                SYSTEM_BASELINE if version == "v0-baseline" else SYSTEM_V1, user, JobPostingLLM
            )
            cost += result.cost_usd
            checked = JobPostingLLM.model_validate(result.value.model_dump())
            if not (parsed.fields.get("body", "").strip() or (parsed.text_from_ocr or "").strip()):
                # Enforce the missing-body rule even if an adapter invents information.
                data = dict.fromkeys(checked.model_dump())
                data.update(company=parsed.fields.get("company", checked.company),
                            title=parsed.fields.get("title", checked.title),
                            location_text=parsed.fields.get("location") or None)
                match = re.search(r"(\d{4})[./-]\s*(\d{1,2})[./-]\s*(\d{1,2})",
                                  parsed.fields.get("deadline", ""))
                if match:
                    try:
                        data["deadline"] = date(*(int(v) for v in match.groups())).isoformat()
                    except ValueError:
                        pass
                checked = JobPostingLLM.model_validate(data)
            return to_domain(checked), cost
        except ValidationError as exc:
            if attempt == max_retries:
                raise
            user += "\n검증 오류를 수정하세요: " + str(exc)
    raise ValueError("refine attempts exhausted")


def refine_step(db: Session, run: PipelineRun, deps: "Deps") -> "StepResult":
    from jobda.pipeline.runner import StepResult

    result = StepResult(0, 0, cost_usd=0.0, meta={"avg_latency_ms": 0})
    regions = RegionNormalizer.from_csv(
        deps.settings.data_dir / "ref/regions.csv", deps.settings.data_dir / "ref/region_aliases.csv"
    )
    rows = db.execute(
        select(RawPosting, ParsedPosting)
        .join(ParsedPosting, ParsedPosting.raw_id == RawPosting.id)
        .where(RawPosting.status == "parsed")
    ).all()
    latency = 0
    for raw, parsed in rows:
        result.in_count += 1
        tracked = _TrackedClient(deps.llm)
        try:
            posting, _ = refine_one(tracked, parsed)
            job = db.scalar(select(Job).where(Job.raw_id == raw.id))
            if job is None:
                job = Job(raw_id=raw.id, site_id=raw.site_id)
                db.add(job)
            data = posting.model_dump(exclude={"location_text"})
            for key, value in data.items():
                setattr(job, key, value)
            job.location_sido, job.location_sigungu = regions.normalize(posting.location_text or "")
            job.source_url, job.refine_model = raw.url, tracked.model
            job.body_status = (parsed.meta or {}).get("body_status") or (
                "text" if parsed.fields.get("body", "").strip()
                else "ocr" if (parsed.text_from_ocr or "").strip() else "empty")
            job.refine_prompt_version, job.content_hash = "v1", parsed.norm_text_hash
            raw.status, raw.error = "refined", None
            result.out_count += 1
        except (LLMRefusal, LLMError, ValueError) as exc:
            raw.status, raw.error = "failed", "refine: " + type(exc).__name__
            result.failed_count += 1
        result.cost_usd = (result.cost_usd or 0.0) + tracked.cost
        latency += tracked.latency
    result.meta["avg_latency_ms"] = latency // max(result.in_count, 1)
    db.flush()
    return result
