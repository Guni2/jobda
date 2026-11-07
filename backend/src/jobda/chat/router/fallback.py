import logging
import time
from dataclasses import replace
from typing import Any

from jobda.chat.router.base import RouteDecision, Router
from jobda.chat.router.jev import JevError
from jobda.chat.router.llm import LLMRouter

logger = logging.getLogger(__name__)


class FallbackRouter:
    def __init__(self, primary: Router, llm: LLMRouter, threshold: float = .7):
        self.primary, self.llm, self.threshold = primary, llm, threshold

    def route(self, message: str, history: list[dict[str, Any]]) -> RouteDecision:
        if isinstance(self.primary, LLMRouter):
            return self.primary.route(message, history)
        started = time.monotonic()
        cost, latency = 0.0, 0
        meta: dict[str, Any] = {"jev_choice": None, "jev_confidence": None, "fallback_reason": "error"}
        try:
            decision = self.primary.route(message, history)
            cost, latency = decision.cost_usd, decision.latency_ms
            if decision.confidence >= self.threshold:
                return decision
            meta = {"jev_choice": decision.route, "jev_confidence": decision.confidence,
                    "fallback_reason": "low_confidence"}
        except Exception as exc:
            if isinstance(exc, JevError):
                cost, latency = exc.cost_usd, exc.latency_ms
                meta["fallback_reason"] = exc.fallback_reason
            else:
                latency = int((time.monotonic() - started) * 1000)
            logger.warning("Router fallback kind=%s status=%s", type(exc).__name__,
                           exc.status if isinstance(exc, JevError) else None)
        result = self.llm.route(message, history)
        return replace(result, router_name="jev→llm", cost_usd=cost + result.cost_usd,
                       latency_ms=latency + result.latency_ms, router_meta=meta)
