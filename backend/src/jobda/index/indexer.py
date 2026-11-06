from typing import TYPE_CHECKING

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from jobda.db.models import Job, JobChunk, PipelineRun, RawPosting
from jobda.index.chunker import chunk_job

if TYPE_CHECKING:
    from jobda.pipeline.runner import Deps, StepResult


def index_step(db: Session, run: PipelineRun, deps: "Deps") -> "StepResult":
    from jobda.pipeline.runner import StepResult

    result = StepResult(0, 0, meta={"chunks": 0})
    rows = db.execute(
        select(RawPosting, Job).join(Job, Job.raw_id == RawPosting.id).where(RawPosting.status == "refined")
    ).all()
    for raw, job in rows:
        result.in_count += 1
        chunks = chunk_job(job)
        vectors = deps.embedder.embed([c.content for c in chunks])
        if len(vectors) != len(chunks) or any(len(v) != 1024 for v in vectors):
            raise ValueError("invalid embedding shape")
        db.execute(delete(JobChunk).where(JobChunk.job_id == job.id))
        for chunk, vector in zip(chunks, vectors, strict=True):
            db.add(
                JobChunk(
                    job_id=job.id,
                    chunk_type=chunk.chunk_type,
                    content=chunk.content,
                    embedding=vector,
                    embed_model=deps.embedder.name,
                )
            )
        raw.status = "indexed"
        result.out_count += 1
        result.meta["chunks"] += len(chunks)
    db.flush()
    return result
