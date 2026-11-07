import logging
import re
import time
from typing import Any

from openai import OpenAI
from pydantic import ValidationError

from jobda.config import Settings
from jobda.llm.base import LLMClient, LLMError, LLMRefusal, LLMResult, T, TextSink
from jobda.llm.demo import demo_handler
from jobda.llm.fake import FakeLLM

logger = logging.getLogger(__name__)

_ESCAPES = {'"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}


def partial_string(snapshot: str, field: str) -> str:
    """Decode the (possibly unfinished) JSON string value of ``field`` in a streaming snapshot.

    The SDK's partial parse leaves a string empty until its closing quote, so the raw text is
    read directly. An escape cut off at the end of the snapshot is held back until it completes.
    """
    match = re.search(r'"' + re.escape(field) + r'"\s*:\s*"', snapshot)
    if match is None:
        return ""
    out: list[str] = []
    i = match.end()
    while i < len(snapshot):
        ch = snapshot[i]
        if ch == '"':
            break
        if ch != "\\":
            out.append(ch)
            i += 1
            continue
        if i + 1 >= len(snapshot):
            break
        code = snapshot[i + 1]
        if code == "u":
            digits = snapshot[i + 2:i + 6]
            if len(digits) < 4:
                break
            out.append(chr(int(digits, 16)))
            i += 6
        else:
            out.append(_ESCAPES.get(code, code))
            i += 2
    return "".join(out)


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
        return self._result(completion, schema, started)

    def structured_stream(
        self, system: str, user: str, schema: type[T], field: str, on_text: TextSink
    ) -> LLMResult[T]:
        """Stream a structured completion, forwarding only new characters of ``field``."""
        started = time.monotonic()
        sent = 0
        try:
            with self.client.chat.completions.stream(
                model=self.model, messages=[{"role": "system", "content": system},
                                           {"role": "user", "content": user}],
                response_format=schema, stream_options={"include_usage": True},
            ) as stream:
                for event in stream:
                    if getattr(event, "type", "") != "content.delta":
                        continue
                    text = partial_string(str(getattr(event, "snapshot", "") or ""), field)
                    if len(text) > sent:
                        on_text(text[sent:])
                        sent = len(text)
                completion = stream.get_final_completion()
        except ValidationError:
            raise
        except Exception as exc:
            status = getattr(exc, "status_code", None)
            logger.warning("LLM stream error kind=%s status=%s", type(exc).__name__, status)
            raise LLMError(type(exc).__name__, status) from None
        result = self._result(completion, schema, started)
        rest = str(getattr(result.value, field, "") or "")
        if len(rest) > sent:
            on_text(rest[sent:])
        return result

    def _result(self, completion: Any, schema: type[T], started: float) -> LLMResult[T]:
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
        return FakeLLM(demo_handler)
    return OpenAIClient(settings.openai_api_key or "", settings.openai_model,
                        settings.openai_price_in_per_mtok, settings.openai_price_out_per_mtok)
