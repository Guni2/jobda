from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobda.db.models import CrawlPattern, ParsedPosting, PipelineRun, RawPosting
from jobda.parse.extractor import REQUIRED_FIELDS, extract_fields
from jobda.pipeline.runner import Deps, StepResult


def parse_step(db: Session, run: PipelineRun, deps: Deps) -> StepResult:
    result = StepResult(0, 0)
    raws = db.scalars(select(RawPosting).where(RawPosting.status == "fetched")).all()
    for raw in raws:
        if raw.crawl_status != "ok":
            result.skipped_count += 1
            continue
        result.in_count += 1
        try:
            pattern = db.scalar(
                select(CrawlPattern).where(
                    CrawlPattern.site_id == raw.site_id,
                    CrawlPattern.page_type == "detail",
                    CrawlPattern.version == raw.pattern_version,
                )
            )
            if pattern is None or raw.html_path is None:
                raise ValueError("missing detail pattern or HTML")
            frame_html = (
                Path(raw.frame_html_path.replace("\\", "/")).read_text(encoding="utf-8")
                if raw.frame_html_path else None
            )
            fields, missing = extract_fields(
                Path(raw.html_path.replace("\\", "/")).read_text(encoding="utf-8"), pattern.fields, frame_html
            )
            required_missing = [name for name in REQUIRED_FIELDS if name in missing]
            if required_missing:
                raw.status = "failed"
                raw.error = "missing: " + ", ".join(required_missing)
                result.failed_count += 1
                continue
            ocr = [deps.ocr.extract(Path(path.replace("\\", "/")).read_bytes()) for path in raw.image_paths]
            parsed = db.scalar(select(ParsedPosting).where(ParsedPosting.raw_id == raw.id))
            if parsed is None:
                parsed = ParsedPosting(raw_id=raw.id)
                db.add(parsed)
            parsed.fields = fields
            parsed.missing_fields = missing
            parsed.text_from_ocr = "\n".join(item.text for item in ocr if item.text)
            parsed.ocr_engine = deps.ocr.name
            parsed.ocr_confidence = sum(item.confidence for item in ocr) / len(ocr) if ocr else None
            raw.status = "parsed"
            raw.error = None
            result.out_count += 1
        except Exception as exc:
            raw.status = "failed"
            raw.error = type(exc).__name__
            result.failed_count += 1
    db.flush()
    return result
