from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import Select, or_

from jobda.db.models import Job


@dataclass
class SearchFilters:
    sido: str | None = None
    sigungu: str | None = None
    career_years: int | None = None
    employment_type: str | None = None
    today: date | None = None


def apply_filters(stmt: Select[Any], f: SearchFilters) -> Select[Any]:
    if f.sido:
        stmt = stmt.where(Job.location_sido == f.sido)
    if f.sigungu:
        # A parent city ("성남시") also matches its districts ("성남시 분당구").
        stmt = stmt.where(
            or_(Job.location_sigungu == f.sigungu, Job.location_sigungu.like(f.sigungu + " %"))
        )
    if f.career_years is not None:
        if f.career_years == 0:
            stmt = stmt.where(Job.career_type.in_(("신입", "무관")))
        else:
            stmt = stmt.where(
                Job.career_type.in_(("경력", "무관")),
                or_(Job.career_min.is_(None), Job.career_min <= f.career_years),
            )
    if f.employment_type:
        stmt = stmt.where(Job.employment_type == f.employment_type)
    return stmt.where(or_(Job.deadline.is_(None), Job.deadline >= (f.today or date.today())))
