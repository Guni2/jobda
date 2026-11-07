from pathlib import Path
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobda.crawl.xpath import apply_xpath
from jobda.db.models import CrawlPattern, ParsedPosting, PipelineRun, RawPosting
from jobda.parse.extractor import REQUIRED_FIELDS, extract_fields
from jobda.parse.saramin import fields_from_api
from jobda.pipeline.runner import Deps, StepResult

BodyStatus = Literal["text", "ocr", "image_blocked", "empty"]


def classify_body(body: str, ocr_text: str, *, has_source_images: bool, has_saved_images: bool) -> BodyStatus:
    if body.strip():
        return "text"
    if ocr_text.strip():
        return "ocr"
    return "image_blocked" if has_source_images and not has_saved_images else "empty"


def parse_step(db: Session, run: PipelineRun, deps: Deps) -> StepResult:
    result = StepResult(0, 0, meta={"body_status":dict.fromkeys(
        ("text", "ocr", "image_blocked", "empty", "api"), 0)})
    raws = db.scalars(select(RawPosting).where(RawPosting.status == "fetched")).all()
    for raw in raws:
        if raw.crawl_status != "ok":
            result.skipped_count += 1
            continue
        result.in_count += 1
        try:
            if raw.api_payload is not None:
                fields = fields_from_api(raw.api_payload)
                missing = [name for name in fields if not fields[name]]
                required_missing = [name for name in REQUIRED_FIELDS if name in missing]
                if required_missing:
                    raw.status = "failed"
                    raw.error = "missing: " + ", ".join(required_missing)
                    result.failed_count += 1
                    continue
                parsed = db.scalar(select(ParsedPosting).where(ParsedPosting.raw_id == raw.id))
                if parsed is None:
                    parsed = ParsedPosting(raw_id=raw.id)
                    db.add(parsed)
                parsed.fields = fields
                parsed.missing_fields = missing
                parsed.text_from_ocr = ""
                parsed.ocr_engine = "none"
                parsed.ocr_confidence = None
                parsed.meta = (parsed.meta or {}) | {"body_status": "api"}
                result.meta["body_status"]["api"] += 1
                raw.status, raw.error = "parsed", None
                result.out_count += 1
                continue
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
            html = Path(raw.html_path.replace("\\", "/")).read_text(encoding="utf-8")
            fields, missing = extract_fields(html, pattern.fields, frame_html)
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
            source_html = (frame_html or "<html/>") if pattern.fields.get("body_frame") else html
            image_urls = (apply_xpath(source_html, pattern.fields["body_images"])
                          if pattern.fields.get("body_images") else [])
            status = classify_body(fields.get("body", ""), parsed.text_from_ocr,
                                   has_source_images=bool(image_urls), has_saved_images=bool(raw.image_paths))
            parsed.meta = (parsed.meta or {}) | {"body_status":status}
            result.meta["body_status"][status] += 1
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
