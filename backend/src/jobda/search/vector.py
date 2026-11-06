from dataclasses import dataclass

from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from jobda.db.models import Job, JobChunk
from jobda.search.filters import SearchFilters, apply_filters


@dataclass
class Hit:
    job_id: int
    score: float


def vector_search(db: Session, query_vec: list[float], f: SearchFilters, k: int = 20) -> list[Hit]:
    try:
        with db.begin_nested():
            db.execute(text("SET LOCAL hnsw.iterative_scan = relaxed_order"))
    except DBAPIError:
        pass
    distance = JobChunk.embedding.cosine_distance(query_vec)
    hits: dict[int, Hit] = {}
    for candidate_count in (k, k * 10):
        # Exact sorting on the retry also supports older pgvector without iterative_scan.
        ordering = distance if candidate_count == k else distance + 0
        stmt = apply_filters(select(JobChunk.job_id, distance).join(Job, Job.id == JobChunk.job_id), f)
        for job_id, score in db.execute(stmt.order_by(ordering).limit(candidate_count)):
            if job_id not in hits:
                hits[job_id] = Hit(job_id, 1 - float(score))
        if len(hits) >= k:
            break
    return sorted(hits.values(), key=lambda h: (-h.score, h.job_id))[:k]
