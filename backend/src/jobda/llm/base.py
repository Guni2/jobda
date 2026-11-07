from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass
class LLMResult(Generic[T]):  # noqa: UP046 - planned public Generic interface
    value: T
    cost_usd: float
    latency_ms: int
    model: str


class LLMRefusal(Exception):
    pass


class LLMError(Exception):
    def __init__(self, kind: str, status: int | None):
        self.kind, self.status = kind, status
        super().__init__(kind)


class LLMClient(Protocol):
    def structured(self, system: str, user: str, schema: type[T]) -> LLMResult[T]: ...


TextSink = Callable[[str], None]


def structured_streaming(  # noqa: UP047 - matches LLMResult's Generic style
    llm: LLMClient, system: str, user: str, schema: type[T], field: str, on_text: TextSink
) -> LLMResult[T]:
    """Run a structured call and push one string field to ``on_text`` as it grows.

    Clients with ``structured_stream`` stream for real; others get the finished text in small
    pieces, so callers handle both the same way.
    """
    stream = getattr(llm, "structured_stream", None)
    if stream is not None:
        result: LLMResult[T] = stream(system, user, schema, field, on_text)
        return result
    result = llm.structured(system, user, schema)
    text = str(getattr(result.value, field, "") or "")
    for i in range(0, len(text), 3):
        on_text(text[i:i + 3])
    return result
