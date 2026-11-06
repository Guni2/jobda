from types import SimpleNamespace as NS

import pytest
from pydantic import BaseModel

from jobda.llm.base import LLMError, LLMRefusal
from jobda.llm.fake import FakeLLM
from jobda.llm.openai_client import OpenAIClient


class Output(BaseModel):
    text: str


def client(message, usage=None):
    completion = NS(choices=[NS(message=message)], usage=usage, model="gpt-4o")
    return NS(chat=NS(completions=NS(parse=lambda **kwargs: completion)))


def test_fake():
    r = FakeLLM(lambda s, u, schema: Output(text="ok")).structured("s", "u", Output)
    assert r.value.text == "ok"
    assert (r.cost_usd, r.latency_ms, r.model) == (0, 0, "fake")


def test_cost():
    c = client(NS(refusal=None, parsed=Output(text="ok")), NS(prompt_tokens=1000000, completion_tokens=0))
    r = OpenAIClient("unused", "gpt-4o", 2.5, 10, client=c).structured("s", "u", Output)
    assert r.cost_usd == 2.5


def test_refusal():
    c = client(NS(refusal="refused", parsed=None))
    with pytest.raises(LLMRefusal):
        OpenAIClient("unused", "gpt-4o", 2.5, 10, client=c).structured("s", "u", Output)


def test_no_parsed():
    with pytest.raises(LLMError) as error:
        OpenAIClient("unused", "gpt-4o", 2.5, 10,
                     client=client(NS(refusal=None, parsed=None))).structured("s", "u", Output)
    assert error.value.kind == "no_parsed"


def test_error_logs_no_payload(caplog):
    def fail(**kwargs):
        raise RuntimeError("sensitive payload")
    c = NS(chat=NS(completions=NS(parse=fail)))
    with pytest.raises(LLMError):
        OpenAIClient("unused", "gpt-4o", 2.5, 10, client=c).structured("s", "u", Output)
    assert "sensitive payload" not in caplog.text
