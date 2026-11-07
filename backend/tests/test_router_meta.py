import httpx
import pytest
from test_jev_router import fallback, payload, primary

from jobda.chat.budget import BudgetGuard
from jobda.chat.service import ChatService
from jobda.db.models import ChatLog
from jobda.index.embedder import FakeEmbedder
from jobda.llm.fake import FakeLLM
from jobda.refine.regions import RegionNormalizer


@pytest.mark.parametrize("kind", ["low_confidence", "error", "timeout", "invalid_response", "success"])
def test_router_metadata_records_only_safe_decision_values(kind):
    def handler(request):
        if kind == "timeout":
            raise httpx.ReadTimeout("secret body", request=request)
        if kind == "error":
            return httpx.Response(401, text="secret body")
        if kind == "invalid_response":
            return httpx.Response(200, json={"private": "secret body"})
        return httpx.Response(200, json=payload(.4 if kind == "low_confidence" else .9))
    result = fallback(primary(handler)).route("q", [])
    assert result.router_meta == {
        "jev_choice": "out_of_scope" if kind in ("low_confidence", "success") else None,
        "jev_confidence": .4 if kind == "low_confidence" else .9 if kind == "success" else None,
        "fallback_reason": None if kind == "success" else kind,
    }
    assert "secret" not in repr(result.router_meta)


def test_jev_request_disambiguates_capabilities_from_specific_faq():
    import json

    def handler(request):
        criteria = json.loads(request.content)["questions"]["route"]["criteria"]
        assert "뭘 할 수 있어" in criteria["smalltalk"]
        assert "자기소개" in criteria["smalltalk"]
        assert "smalltalk" in criteria["faq"]
        return httpx.Response(200, json=payload(.9, "smalltalk"))
    assert primary(handler).route("안녕! 너는 뭘 할 수 있어?", []).route == "smalltalk"


def test_chat_persists_router_meta_separately_from_slots(db):
    router = fallback(primary(lambda r: httpx.Response(200, json=payload(.4, "smalltalk"))))
    llm = FakeLLM(lambda *a: pytest.fail("faq has no generated answer"))
    service = ChatService(db, router, llm, FakeEmbedder(), RegionNormalizer([], []), BudgetGuard(db, 2))
    result = service.handle("s", "q", [], None)
    log = db.get(ChatLog, result.chat_log_id)
    assert log.router_meta["fallback_reason"] == "low_confidence"
    assert "fallback_reason" not in log.slots


def test_reactions_break_down_fallback_reasons(client, db):
    for reason in ("low_confidence", "error", "timeout", "invalid_response", None):
        log = ChatLog(session_id="s", user_message="q", route="faq", route_confidence=.9,
                      router_name="jev→llm", answer="a")
        log.router_meta = {"fallback_reason": reason} if reason else {}
        db.add(log)
    db.flush()
    response = client.get("/api/admin/reactions", headers={"x-admin-token": "dev-admin"})
    assert response.status_code == 200
    assert response.json()["router_fallback_reasons"] == {
        "low_confidence": 1, "error": 1, "timeout": 1, "invalid_response": 1, "unknown": 1,
    }


def test_smalltalk_prompt_identifies_service_and_capabilities(db):
    from test_chat_service import FixedRouter

    from jobda.chat.service import SmalltalkOut

    def handler(system, user, schema):
        assert "채용공고 추천 서비스 잡다" in system
        assert "지역·직무·경력·기술" in system
        assert "서비스 안내" in system
        assert "무엇이든" in system
        return SmalltalkOut(answer_text="잡다입니다.")
    service = ChatService(db, FixedRouter("smalltalk"), FakeLLM(handler), FakeEmbedder(),
                          RegionNormalizer([], []), BudgetGuard(db, 2))
    assert service.handle("s", "안녕! 너는 뭘 할 수 있어?", [], None).answer


def test_out_of_scope_identifies_service_and_capabilities(db):
    from test_chat_service import FixedRouter

    service = ChatService(db, FixedRouter("out_of_scope"), None, FakeEmbedder(),
                          RegionNormalizer([], []), BudgetGuard(db, 2))
    answer = service.handle("s", "오늘 날씨 어때?", [], None).answer
    assert "채용공고 추천 서비스 잡다" in answer
    assert "지역·직무·경력·기술" in answer
    assert "서비스 안내" in answer
