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
