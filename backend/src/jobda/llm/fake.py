from collections.abc import Callable
from typing import cast

from pydantic import BaseModel

from jobda.llm.base import LLMResult, T


class FakeLLM:
    def __init__(self, handler: Callable[[str, str, type[BaseModel]], BaseModel]):
        self.handler = handler

    def structured(self, system: str, user: str, schema: type[T]) -> LLMResult[T]:
        return LLMResult(cast(T, self.handler(system, user, schema)), 0.0, 0, "fake")
