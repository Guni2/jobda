from dataclasses import dataclass
from typing import Literal

from jobda.db.models import Job


@dataclass
class Chunk:
    chunk_type: Literal["summary", "responsibilities", "requirements", "preferences"]
    content: str


def chunk_job(job: Job) -> list[Chunk]:
    summary = (
        f"{job.company} | {job.title} | {job.job_category or ''} | "
        f"{job.location_sido or ''} {job.location_sigungu or ''} | {job.career_type or ''} | "
        f"필수: {', '.join(job.required_skills or [])}"
    )
    chunks = [Chunk("summary", summary)]
    for name in ("responsibilities", "requirements", "preferences"):
        value = getattr(job, name)
        if value and value.strip():
            chunks.append(Chunk(name, value))
    return chunks
