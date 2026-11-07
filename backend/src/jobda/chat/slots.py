import json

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


def extract_slots(llm: LLMClient, message: str, prev: Slots) -> Slots:
    result = llm.structured(
        "질문에서 새로 명시한 직무·지역·경력 연수·기술·고용형태만 추출하세요. "
        "location은 사용자가 쓴 한국어 지명 그대로 반환하세요(예: 강남). 영문으로 번역하지 마세요. "
        "미지정 값은 null, 기술은 []. 신입=0년. 스킬 표기 파이썬=Python, 자바=Java, 스프링=Spring. "
        "'개발자'·'엔지니어'·'디자이너'처럼 넓은 직무 표현도 job_category로 그대로 반환하세요(예: 개발자). "
        "연수 없이 '경력'만 말하면 career_years는 null입니다.",
        json.dumps({"message": message, "prev": prev.model_dump()}, ensure_ascii=False),
        SlotsLLM,
    )
    data = prev.model_dump()
    data.update({k: v for k, v in result.value.model_dump().items() if v is not None and k != "skills"})
    data["skills"] = list(dict.fromkeys(prev.skills + result.value.skills))
    return Slots.model_validate(data)
