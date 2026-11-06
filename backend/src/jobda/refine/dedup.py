import re
import unicodedata
from hashlib import sha256
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobda.db.models import ParsedPosting, PipelineRun, RawPosting

if TYPE_CHECKING:
    from jobda.pipeline.runner import Deps, StepResult


def normalize_text(s: str) -> str:
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", s).lower())


def content_hash(company: str, title: str, body: str, ocr: str) -> str:
    return sha256("\x1f".join(normalize_text(v) for v in (company, title, body, ocr)).encode()).hexdigest()


def dedup_step(db: Session, run: PipelineRun, deps: "Deps | None") -> "StepResult":
    from jobda.pipeline.runner import StepResult

    result = StepResult(0, 0)
    rows = db.execute(select(RawPosting, ParsedPosting).join(
        ParsedPosting, ParsedPosting.raw_id == RawPosting.id).where(
        RawPosting.status == "parsed").order_by(RawPosting.id)).all()
    for raw, parsed in rows:
        result.in_count += 1
        fields = parsed.fields
        parsed.norm_text_hash = content_hash(
            fields.get("company", ""), fields.get("title", ""), fields.get("body", ""), parsed.text_from_ocr)
        db.flush()
        earlier = db.scalar(select(RawPosting.id).join(ParsedPosting, ParsedPosting.raw_id == RawPosting.id)
            .where(RawPosting.id < raw.id, ParsedPosting.norm_text_hash == parsed.norm_text_hash)
            .order_by(RawPosting.id).limit(1))
        if earlier is not None:
            raw.status, raw.duplicate_of = "duplicate", earlier
            result.skipped_count += 1
        else:
            raw.duplicate_of = None
            result.out_count += 1
    db.flush()
    return result
