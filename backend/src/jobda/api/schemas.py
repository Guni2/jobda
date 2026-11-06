from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from jobda.chat.service import JobCardData
from jobda.chat.slots import Slots

EventType = Literal["impression", "click_source", "feedback_up", "feedback_down", "save", "unsave"]


class SlotsView(Slots):
    pass


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    session_id: str
    message: str = Field(min_length=1, max_length=1000)
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)
    slots: SlotsView | None = None

    @field_validator("session_id")
    @classmethod
    def uuid_session(cls, value: str) -> str:
        return str(UUID(value))


class JobCard(BaseModel):
    id: int
    company: str
    title: str
    location: str
    career_label: str
    employment_type: str | None
    deadline: date | None
    d_day: int | None
    skills: list[str]
    matched_skills: list[str]
    reason: str
    source_url: str


class ChatResponse(BaseModel):
    answer: str
    route: str
    slots: SlotsView
    jobs: list[JobCard]
    chat_log_id: int


class PopularJob(BaseModel):
    id: int
    company: str
    title: str
    location: str
    deadline: date | None
    count: int


class EventIn(BaseModel):
    session_id: str
    type: EventType
    job_id: int
    chat_log_id: int | None = None

    @field_validator("session_id")
    @classmethod
    def uuid_session(cls, value: str) -> str:
        return str(UUID(value))


def card_view(card: JobCardData) -> JobCard:
    j = card.job
    career = (
        "경력무관"
        if j.career_type == "무관"
        else ("신입" if j.career_type == "신입" else f"경력 {j.career_min or 0}년+")
    )
    return JobCard(
        id=j.id,
        company=j.company,
        title=j.title,
        location=" ".join(filter(None, (j.location_sido, j.location_sigungu))),
        career_label=career,
        employment_type=j.employment_type,
        deadline=j.deadline,
        d_day=(j.deadline - date.today()).days if j.deadline else None,
        skills=j.required_skills,
        matched_skills=card.matched_skills,
        reason=card.reason,
        source_url=j.source_url,
    )
