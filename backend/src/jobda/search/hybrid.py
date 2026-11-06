from collections import defaultdict

from sqlalchemy.orm import Session

from jobda.index.embedder import Embedder
from jobda.search.filters import SearchFilters
from jobda.search.keyword import keyword_search
from jobda.search.vector import Hit, vector_search


def rrf_merge(lists: list[list[Hit]], k: int = 60, top: int = 20) -> list[Hit]:
    scores: dict[int, float] = defaultdict(float)
    for hits in lists:
        seen = set()
        for rank, hit in enumerate(hits, 1):
            if hit.job_id not in seen:
                scores[hit.job_id] += 1 / (k + rank)
                seen.add(hit.job_id)
    return [Hit(j, s) for j, s in sorted(scores.items(), key=lambda x: (-x[1], x[0]))[:top]]


def hybrid_search(
    db: Session, embedder: Embedder, query: str, skills: list[str], f: SearchFilters, k: int = 20
) -> list[Hit]:
    return rrf_merge(
        [vector_search(db, embedder.embed([query])[0], f, k), keyword_search(db, skills, f, k)], top=k
    )
