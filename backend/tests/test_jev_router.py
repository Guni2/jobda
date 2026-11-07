import json
from pathlib import Path

import httpx
import pytest

from jobda.chat.budget import BudgetGuard
from jobda.chat.router import LLMRouter, RouteOut
from jobda.chat.service import ChatService
from jobda.config import Settings
from jobda.db.models import ChatLog
from jobda.index.embedder import FakeEmbedder
from jobda.llm.base import LLMResult
from jobda.llm.fake import FakeLLM
from jobda.refine.regions import RegionNormalizer


def settings(**kwargs):
    return Settings(database_url="postgresql+psycopg://x/y", llm_provider="fake",
                    jev_api_key="test-key", router=kwargs.pop("router", "jev"), _env_file=None, **kwargs)


def payload(confidence=.9, choice="out_of_scope"):
    probabilities = dict.fromkeys(("recommend", "faq", "smalltalk", "out_of_scope"), 0.)
    probabilities[choice] = 1.
    return {"model": "jev-1.14.0", "answers": {"route": {
        "type": "choice", "choice": choice, "confidence": confidence,
        "probabilities": probabilities}}, "usage": {"input_tokens": 1000, "output_tokens": 12}}


def primary(handler):
    from jobda.chat.router.jev import JevRouter
    return JevRouter(settings(), transport=httpx.MockTransport(handler))


def fallback(router, threshold=.7):
    from jobda.chat.router.fallback import FallbackRouter
    llm = FakeLLM(lambda *a: RouteOut(route="faq", confidence=.95))
    return FallbackRouter(router, LLMRouter(llm), threshold)


def test_documented_request_and_choice():
    def handler(request):
        assert str(request.url) == "https://api.typesafe.ai/v1/systemone"
        assert request.headers["authorization"] == "Bearer test-key"
        body = json.loads(request.content)
        assert body["model"] == "jev-1.14.0"
        assert body["state"] == {"message": "질문", "history": []}
        question = body["questions"]["route"]
        assert question["type"] == "choice"
        assert set(question["criteria"]) == {"recommend", "faq", "smalltalk", "out_of_scope"}
        return httpx.Response(200, json=payload())
    result = fallback(primary(handler)).route("질문", [])
    assert (result.route, result.router_name, result.confidence) == ("out_of_scope", "jev", .9)
    assert result.cost_usd == pytest.approx(.000042)


@pytest.mark.parametrize("confidence,expected", [(.69,"jev→llm"),(.7,"jev"),(.9,"jev")])
def test_confidence_boundary(confidence, expected):
    result = fallback(primary(lambda r: httpx.Response(200, json=payload(confidence)))).route("q", [])
    assert result.router_name == expected
    assert result.cost_usd == pytest.approx(.000042)
    assert result.route == ("faq" if expected == "jev→llm" else "out_of_scope")


@pytest.mark.parametrize("status", [400,401,403,413,415,422,429,500,529])
def test_http_error_falls_back_without_secret(status, caplog):
    result = fallback(primary(lambda r: httpx.Response(status, text="test-key"))).route("q", [])
    assert (result.route, result.router_name) == ("faq", "jev→llm")
    assert "test-key" not in caplog.text


def test_timeout_falls_back():
    def handler(request):
        raise httpx.ReadTimeout("private", request=request)
    assert fallback(primary(handler)).route("q", []).router_name == "jev→llm"


@pytest.mark.parametrize("body", [{}, {"answers": {"route": {"choice": "unknown"}}}, payload(1.1)])
def test_invalid_response_falls_back(body):
    assert fallback(primary(lambda r: httpx.Response(200,json=body))).route("q", []).router_name == "jev→llm"


def test_missing_key_and_explicit_llm(caplog):
    from jobda.chat.router import make_router
    s = settings()
    s.jev_api_key = None
    llm = FakeLLM(lambda *a: RouteOut(route="faq", confidence=.9))
    assert make_router(s, llm).route("q", []).router_name == "llm"
    assert "JEV_API_KEY" in caplog.text
    s.router = "llm"
    assert isinstance(make_router(s, llm), LLMRouter)


def test_startup_warning_without_key(caplog):
    from jobda.chat.router import warn_missing_jev_key
    s = settings()
    s.jev_api_key = None
    warn_missing_jev_key(s)
    assert "JEV_API_KEY" in caplog.text


@pytest.mark.parametrize("confidence,name", [(.9,"jev"),(.3,"jev→llm")])
def test_chat_log_router_and_total_cost(db, confidence, name):
    from jobda.chat.router.fallback import FallbackRouter
    class PaidLLM:
        def structured(self, system, user, schema):
            return LLMResult(RouteOut(route="out_of_scope", confidence=.9), .01, 5, "paid")
    router = FallbackRouter(primary(lambda r: httpx.Response(200,json=payload(confidence))),
                            LLMRouter(PaidLLM()), .7)
    unused_llm = FakeLLM(lambda *a: pytest.fail("unexpected LLM call"))
    service = ChatService(db, router, unused_llm, FakeEmbedder(), RegionNormalizer.from_csv(
        Path("../data/ref/regions.csv"),Path("../data/ref/region_aliases.csv")), BudgetGuard(db, 2))
    result = service.handle("s", "q", [], None)
    log = db.get(ChatLog, result.chat_log_id)
    assert log.router_name == name
    assert log.cost_usd == pytest.approx(.000042 + (.01 if name == "jev→llm" else 0))
    assert log.latency_ms["route"] >= (5 if name == "jev→llm" else 0)


def test_secret_and_threshold_validation():
    assert "test-key" not in repr(settings())
    with pytest.raises(ValueError):
        settings(router_confidence_threshold=1.1)


def test_llm_primary_does_not_fall_back():
    from jobda.chat.router.fallback import FallbackRouter
    llm = LLMRouter(FakeLLM(lambda *a: RouteOut(route="smalltalk", confidence=.1)))
    unused = LLMRouter(FakeLLM(lambda *a: pytest.fail("LLM primary must not fall back")))
    result = FallbackRouter(llm, unused).route("안녕", [])
    assert (result.route, result.router_name, result.confidence) == ("smalltalk", "llm", .1)


@pytest.mark.live
def test_jev_live():
    from jobda.chat.router.jev import JevRouter
    from jobda.config import get_settings
    s = get_settings()
    if not s.jev_api_key:
        pytest.skip("JEV_API_KEY is absent")
    assert JevRouter(s).route("백엔드 공고 추천해줘", []).route == "recommend"
