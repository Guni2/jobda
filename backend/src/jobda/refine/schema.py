from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class JobPosting(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company: str = Field(description="회사명")
    title: str = Field(description="공고 제목")
    job_category: str | None = Field(description="직무")
    location_text: str | None = Field(description="근무 지역 원문")
    career_type: Literal["신입", "경력", "무관"] | None = Field(description="경력 유형")
    career_min: int | None = Field(description="최소 경력 연수")
    career_max: int | None = Field(description="최대 경력 연수")
    education: str | None = Field(description="학력")
    employment_type: str | None = Field(description="고용 형태")
    salary_text: str | None = Field(description="급여 원문")
    required_skills: list[str] | None = Field(default_factory=list, description="필수 기술")
    preferred_skills: list[str] | None = Field(default_factory=list, description="우대 기술")
    responsibilities: str | None = Field(default="", description="주요 업무")
    requirements: str | None = Field(default="", description="자격 요건")
    preferences: str | None = Field(default="", description="우대 사항")
    deadline: date | None = Field(description="마감일")
