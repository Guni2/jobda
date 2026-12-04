from datetime import date, datetime
from datetime import date as Date
from typing import Any, Literal
from urllib.parse import urlparse
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator, model_validator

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
    seen_job_ids: list[int] = Field(default_factory=list, max_length=200)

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
    body_status: Literal["text", "ocr", "image_blocked", "empty", "api"]


class ChatResponse(BaseModel):
    follow_up: str = ""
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
        "경력 미기재" if j.career_type is None else "경력무관"
        if j.career_type == "무관"
        else ("신입" if j.career_type == "신입" else f"경력 {j.career_min or 0}년+")
    )
    return JobCard(
        id=j.id,
        company=j.company,
        title=j.title,
        location=" ".join(filter(None, (j.location_sido, j.location_sigungu))) or "지역 정보 없음",
        career_label=career,
        employment_type=j.employment_type,
        deadline=j.deadline,
        d_day=(j.deadline - date.today()).days if j.deadline else None,
        skills=j.required_skills or [],
        matched_skills=card.matched_skills,
        reason=card.reason,
        source_url=j.source_url,
        body_status=j.body_status,
    )


class Kpis(BaseModel):
    collected: int = 0
    refined: int = 0
    stored: int = 0
    failed: int = 0
    searchable: int = 0
    total_jobs: int = 0


class StepView(BaseModel):
    step: str
    in_count: int = 0
    out_count: int = 0
    failed_count: int = 0
    skipped_count: int = 0
    duration_ms: int = 0
    cost_usd: float | None = None
    status: Literal["done", "partial", "waiting"] = "waiting"
    meta: dict[str, Any] = Field(default_factory=dict)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def pass_rate(self) -> float:
        denominator = (
            self.in_count - int(self.meta.get("duplicates", 0)) - int(self.meta.get("unchanged", 0))
            if self.step == "crawl" and not self.meta.get("funnel") else self.in_count
        )
        if denominator <= 0:
            return 1.0 if self.step == "crawl" else 0.0
        return self.out_count / denominator


class DailyCount(BaseModel):
    date: Date
    stored: int


class RunView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    trigger: str
    started_at: datetime
    finished_at: datetime | None
    status: str


class Overview(BaseModel):
    date: Date
    kpis: Kpis
    by_site: dict[str, int]
    disabled_sites: dict[str, str | None] = Field(default_factory=dict)
    steps: list[StepView]
    daily: list[DailyCount]
    last_run: RunView | None


class Failure(BaseModel):
    raw_id: int
    site: str
    source_id: str
    step: str
    error: str


class JobCount(BaseModel):
    id: int
    company: str
    title: str
    count: int


class JobClick(JobCount):
    ctr: float


class Feedback(BaseModel):
    up: int
    down: int


class RouterStats(BaseModel):
    router_name: str
    count: int
    avg_latency_ms: float


class Reactions(BaseModel):
    top_recommended: list[JobCount]
    top_clicked: list[JobClick]
    feedback: Feedback
    routes: dict[str, int]
    routers: list[RouterStats] = Field(default_factory=list)
    router_fallback_rate: float = 0
    router_fallback_reasons: dict[str, int] = Field(default_factory=dict)


class SiteIn(BaseModel):
    name: str = Field(min_length=1)
    base_domain: str = Field(min_length=1)
    asset_domains: list[str] = Field(default_factory=list)
    list_url: str
    enabled: bool = True
    disabled_reason: str | None = None
    request_delay_sec: float = Field(default=3.0, ge=3.0)
    max_requests_per_run: int = Field(default=100, ge=1, le=100)
    cache_ttl_hours: int = Field(default=24, ge=1)

    @model_validator(mode="after")
    def registered_domain(self) -> "SiteIn":
        for host in self.asset_domains:
            parsed = urlparse("https://" + host)
            if (parsed.hostname != host or parsed.path or parsed.query or parsed.fragment
                    or parsed.port is not None or parsed.username or "." not in host):
                raise ValueError("이미지 도메인은 URL이 아닌 호스트 이름으로 입력하세요.")
        url = urlparse(self.list_url)
        official_api = (
            self.base_domain == "www.saramin.co.kr" and url.scheme == "https"
            and url.netloc == "oapi.saramin.co.kr" and url.path == "/job-search"
        )
        if (url.scheme not in ("http", "https") or url.username
                or (url.hostname != self.base_domain and not official_api)):
            raise ValueError("목록 URL은 등록된 도메인의 http(s) URL이어야 합니다.")
        return self


class SiteView(SiteIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    fetch_mode: Literal["crawl", "api"] = "crawl"
    robots_checked_at: datetime | None
    robots_allowed: bool | None


class PatternIn(BaseModel):
    fields: dict[str, str]
    sample_url: str = ""


class PatternView(PatternIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    site_id: int
    page_type: str
    version: int
    is_active: bool
