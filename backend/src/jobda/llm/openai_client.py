import logging
import time
from typing import Any

from openai import OpenAI
from pydantic import ValidationError

from jobda.config import Settings
from jobda.llm.base import LLMClient, LLMError, LLMRefusal, LLMResult, T
from jobda.llm.fake import FakeLLM

logger = logging.getLogger(__name__)


class OpenAIClient:
    def __init__(self, api_key: str, model: str, price_in: float, price_out: float,
                 *, client: Any = None):
        self.client = client if client is not None else OpenAI(api_key=api_key)
        self.model, self.price_in, self.price_out = model, price_in, price_out

    def structured(self, system: str, user: str, schema: type[T]) -> LLMResult[T]:
        started = time.monotonic()
        try:
            completion = self.client.chat.completions.parse(
                model=self.model, messages=[{"role": "system", "content": system},
                                           {"role": "user", "content": user}], response_format=schema)
        except ValidationError:
            raise
        except Exception as exc:
            status = getattr(exc, "status_code", None)
            logger.warning("LLM error kind=%s status=%s", type(exc).__name__, status)
            raise LLMError(type(exc).__name__, status) from None
        message = completion.choices[0].message
        if message.refusal:
            raise LLMRefusal(message.refusal)
        if message.parsed is None:
            raise LLMError("no_parsed", None)
        value = schema.model_validate(message.parsed.model_dump())
        usage = completion.usage
        cost = 0.0 if usage is None else (
            usage.prompt_tokens * self.price_in + usage.completion_tokens * self.price_out) / 1e6
        return LLMResult(value, cost, int((time.monotonic() - started) * 1000), completion.model)


def make_llm(settings: Settings) -> LLMClient:
    if settings.llm_provider == "fake":
        return FakeLLM(lambda system, user, schema: schema.model_validate_json(user))
    return OpenAIClient(settings.openai_api_key or "", settings.openai_model,
                        settings.openai_price_in_per_mtok, settings.openai_price_out_per_mtok)
