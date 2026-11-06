import pytest
from sqlalchemy import select

from jobda.config import Settings
from jobda.db.models import Job, ParsedPosting, PipelineRun, RawPosting, Site
from jobda.llm.base import LLMRefusal
from jobda.llm.fake import FakeLLM
from jobda.pipeline.runner import Deps
from jobda.refine.openai_schema import JobPostingLLM, to_domain
from jobda.refine.refiner import refine_one, refine_step


def posting(**overrides):
    values = dict(
        company="A",
        title="백엔드 개발자",
        job_category="백엔드",
        location_text="서울 강남구",
        career_type="신입",
        career_min=None,
        career_max=None,
        education=None,
        employment_type="정규직",
        salary_text=None,
        required_skills=["Python"],
        preferred_skills=[],
        responsibilities="개발",
        requirements="Python",
        preferences="",
        deadline=None,
    )
    return JobPostingLLM.model_construct(**(values | overrides))


def test_llm_schema_is_strict_compatible():
    s = JobPostingLLM.model_json_schema()
    assert set(s["required"]) == set(s["properties"])
    assert all("default" not in p for p in s["properties"].values())
    assert s["additionalProperties"] is False


def test_retry_then_success():
    calls = []

    def handler(s, u, schema):
        calls.append(u)
        return posting(career_type="인턴") if len(calls) == 1 else posting()

    job, cost = refine_one(FakeLLM(handler), ParsedPosting(fields={}, text_from_ocr=""))
    assert job.career_type == "신입"
    assert cost == 0
    assert len(calls) == 2
    assert "career_type" in calls[1]


def test_date_invalid_becomes_null():
    assert to_domain(posting(deadline="not-date")).deadline is None


def setup(db, llm):
    s = Site(name="site", base_domain="site", list_url="u")
    db.add(s)
    db.flush()
    raw = RawPosting(site_id=s.id, source_id="1", url="https://site/1", raw_hash="h", status="parsed")
    run = PipelineRun()
    db.add_all([raw, run])
    db.flush()
    db.add(ParsedPosting(raw_id=raw.id, fields={"company": "A", "title": "개발자"}, norm_text_hash="h"))
    db.flush()
    return raw, run, Deps(Settings(database_url="postgresql+psycopg://x/y"), None, None, llm, None)


def test_refine_step_creates_job(db):
    raw, run, deps = setup(db, FakeLLM(lambda *a: posting()))
    result = refine_step(db, run, deps)
    job = db.scalar(select(Job).where(Job.raw_id == raw.id))
    assert result.out_count == 1
    assert job.location_sido == "서울"
    assert job.location_sigungu == "강남구"
    assert job.source_url == raw.url
    assert raw.status == "refined"
    raw.status = "parsed"
    refine_step(db, run, deps)
    assert len(db.scalars(select(Job)).all()) == 1


def test_refusal_marks_failed(db):
    def refusal(*args):
        raise LLMRefusal("no")

    raw, run, deps = setup(db, FakeLLM(refusal))
    assert refine_step(db, run, deps).failed_count == 1
    assert raw.status == "failed"


def test_retry_exhausted():
    with pytest.raises(ValueError):
        refine_one(
            FakeLLM(lambda *a: posting(career_type="인턴")), ParsedPosting(fields={}, text_from_ocr="")
        )
