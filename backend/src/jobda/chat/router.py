import json
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from jobda.llm.base import LLMClient

Route = Literal["recommend", "faq", "smalltalk", "out_of_scope"]


@dataclass
class RouteDecision:
    route: Route
    confidence: float
    router_name: str
    latency_ms: int


class Router(Protocol):
    def route(self, message: str, history: list[dict[str, Any]]) -> RouteDecision: ...


class RouteOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    route: Route
    confidence: float = Field(ge=0, le=1)


class LLMRouter:
    def __init__(self, llm: LLMClient):
        self.llm = llm

    def route(self, message: str, history: list[dict[str, Any]]) -> RouteDecision:
        result = self.llm.structured(
            "채용공고 추천·조건 변경은 recommend, 서비스 안내는 faq, 인사는 smalltalk, "
            "채용과 무관한 요청은 out_of_scope로 분류하세요.",
            json.dumps({"message": message, "history": history}, ensure_ascii=False),
            RouteOut,
        )
        return RouteDecision(result.value.route, result.value.confidence, "llm", result.latency_ms)
