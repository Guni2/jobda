from sqlalchemy import select
from sqlalchemy.orm import Session

from jobda.db.models import Job
from jobda.search.filters import SearchFilters, apply_filters
from jobda.search.vector import Hit


def keyword_search(db: Session, skills: list[str], f: SearchFilters, k: int = 20) -> list[Hit]:
    if not skills:
        return []
    stmt = apply_filters(select(Job).where(Job.required_skills.overlap(skills)), f)
    wanted = set(skills)
    hits = [Hit(j.id, float(len(wanted & set(j.required_skills or [])))) for j in db.scalars(stmt)]
    return sorted(hits, key=lambda h: (-h.score, h.job_id))[:k]
