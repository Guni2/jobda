import json
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from jobda.llm.base import LLMClient


class Slots(BaseModel):
    job_category: str | None = None
    location: str | None = None
    career_years: int | None = Field(default=None, ge=0)
    skills: list[str] = Field(default_factory=list)
    employment_type: str | None = None

    def is_searchable(self) -> bool:
        return bool((self.job_category and self.job_category.strip()) or self.skills)


class SlotsLLM(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job_category: str | None
    location: str | None = Field(description="사용자가 쓴 한국어 지명 그대로 반환. 예: 강남. 영문 번역 금지.")
    career_years: int | None = Field(ge=0)
    skills: list[str]
    employment_type: str | None
    exclude_shown: bool = Field(
        description="이미 보여준 공고를 빼고 다른 공고를 원하면 true. "
        "예: '다른 공고', '방금 거 말고', '더 보여줘'."
    )


SLOTS_PROMPT = (
    "이번 질문에서 새로 명시하거나 바꾼 직무·지역·경력 연수·기술·고용형태만 추출하세요. "
    "history는 직전 대화이고 prev는 지금까지 모인 조건입니다. "
    "사용자가 조건을 바꾸면('풀스택으로 보여줘', '판교 말고 강남') 바뀐 새 값을 반환하세요. "
    "location은 사용자가 쓴 한국어 지명 그대로 반환하세요(예: 강남). 영문으로 번역하지 마세요. "
    "미지정 값은 null, 기술은 []. 신입=0년. 스킬 표기 파이썬=Python, 자바=Java, 스프링=Spring. "
    "'개발자'·'엔지니어'·'디자이너'처럼 넓은 직무 표현도 job_category로 그대로 반환하세요(예: 개발자). "
    "연수 없이 '경력'만 말하면 career_years는 null입니다. "
    "exclude_shown은 이미 보여준 공고를 빼고 다른 공고를 원할 때만 true입니다."
)


def extract_turn(
    llm: LLMClient, message: str, prev: Slots, history: list[dict[str, Any]] | None = None
) -> tuple[Slots, bool]:
    """Merge this turn's conditions into ``prev``; also report whether shown postings should go."""
    result = llm.structured(
        SLOTS_PROMPT,
        json.dumps({"message": message, "prev": prev.model_dump(), "history": (history or [])[-6:]},
                   ensure_ascii=False),
        SlotsLLM,
    )
    data = prev.model_dump()
    new = result.value.model_dump(exclude={"exclude_shown"})
    if new["job_category"] is None:
        explicit = re.findall(r"(?:^|\s)(백엔드|프론트엔드|풀스택)(?=\s|$)", message)
        if len(explicit) == 1:
            new["job_category"] = explicit[0]
    data.update({k: v for k, v in new.items() if v is not None and k != "skills"})
    data["skills"] = list(dict.fromkeys(prev.skills + result.value.skills))
    return Slots.model_validate(data), result.value.exclude_shown


def extract_slots(llm: LLMClient, message: str, prev: Slots) -> Slots:
    return extract_turn(llm, message, prev)[0]
