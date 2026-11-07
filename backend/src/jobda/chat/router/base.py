from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

Route = Literal["recommend", "faq", "smalltalk", "out_of_scope"]


@dataclass
class RouteDecision:
    route: Route
    confidence: float
    router_name: str
    latency_ms: int
    cost_usd: float = 0.0
    router_meta: dict[str, Any] = field(default_factory=dict)


class Router(Protocol):
    def route(self, message: str, history: list[dict[str, Any]]) -> RouteDecision: ...
