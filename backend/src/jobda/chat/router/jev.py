import math
import time
from typing import Any, Literal

import httpx
from pydantic import BaseModel, Field, model_validator

from jobda.chat.router.base import Route, RouteDecision
from jobda.config import Settings

# Verified 2026-11-07: https://docs.typesafe.ai/primitives/choice and /api/system-one
CRITERIA = {
    "recommend": "채용공고 추천, 직무·기술·지역·경력 조건 검색 및 이전 추천 조건 변경",
    "faq": ("잡다의 이용 방법, 추천 원리, 데이터 출처 등 구체적인 서비스 질문. "
            "인사나 자기소개 요청은 smalltalk"),
    "smalltalk": "인사, 감사, 자기소개 및 할 수 있는 일 소개 요청. 예: 안녕! 너는 뭘 할 수 있어?",
    "out_of_scope": "채용 추천 및 서비스 안내와 무관한 요청",
}


class ChoiceAnswer(BaseModel):
    type: Literal["choice"]
    choice: Route
    confidence: float = Field(ge=0, le=1)
    probabilities: dict[Route, float]

    @model_validator(mode="after")
    def validate_distribution(self) -> "ChoiceAnswer":
        values = list(self.probabilities.values())
        if (set(self.probabilities) != set(CRITERIA)
                or any(not math.isfinite(p) or not 0 <= p <= 1 for p in values)
                or not math.isclose(sum(values), 1, abs_tol=1e-4)
                or self.probabilities[self.choice] != max(values)):
            raise ValueError("Invalid Choice distribution")
        return self


class Usage(BaseModel):
    input_tokens: int = Field(ge=0, strict=True)


class JevError(Exception):
    def __init__(self, kind: str, status: int | None, latency_ms: int, cost_usd: float = 0):
        self.kind, self.status = kind, status
        self.latency_ms, self.cost_usd = latency_ms, cost_usd
        super().__init__(kind)

    @property
    def fallback_reason(self) -> str:
        if self.kind in ("TimeoutException", "ReadTimeout", "ConnectTimeout", "WriteTimeout", "PoolTimeout"):
            return "timeout"
        if self.kind in ("ValueError", "ValidationError", "KeyError", "TypeError", "JSONDecodeError"):
            return "invalid_response"
        return "error"


class JevRouter:
    def __init__(self, settings: Settings, *, transport: httpx.BaseTransport | None = None):
        self.settings, self.transport = settings, transport

    def route(self, message: str, history: list[dict[str, Any]]) -> RouteDecision:
        started = time.monotonic()
        cost = 0.0
        status: int | None = None
        try:
            key = self.settings.jev_api_key
            if key is None or not key.get_secret_value().strip():
                raise ValueError("Missing Jev key")
            # Bounded single attempt: fallback rather than adding SDK retries to chat latency.
            with httpx.Client(timeout=10.0, transport=self.transport) as client:
                response = client.post(
                    self.settings.jev_base_url.rstrip("/") + "/systemone",
                    headers={"Authorization": "Bearer " + key.get_secret_value()},
                    json={"model": self.settings.jev_model,
                          "state": {"message": message, "history": history},
                          "questions": {"route": {"type": "choice",
                              "instructions": "사용자의 현재 질문 의도를 대화 맥락에 따라 분류하세요.",
                              "criteria": CRITERIA}}},
                )
                status = response.status_code
                response.raise_for_status()
                body = response.json()
                usage = Usage.model_validate(body["usage"])
                cost = usage.input_tokens * self.settings.jev_price_in_per_mtok / 1_000_000
                answer = ChoiceAnswer.model_validate(body["answers"]["route"])
            return RouteDecision(answer.choice, answer.confidence, "jev",
                                 int((time.monotonic() - started) * 1000), cost,
                                 {"jev_choice": answer.choice, "jev_confidence": answer.confidence,
                                  "fallback_reason": None})
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            # Never retain response bodies, request headers, messages or exception strings in logs.
            raise JevError(type(exc).__name__, status,
                           int((time.monotonic() - started) * 1000), cost) from None
