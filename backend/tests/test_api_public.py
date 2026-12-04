import json
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from jobda.api.deps import get_db
from jobda.api.main import create_app
from jobda.chat.budget import BudgetGuard
from jobda.db.models import Event, Job
from jobda.search.vector import Hit


def request(**changes):
    return dict(session_id=str(uuid4()), message="백엔드 신입 추천", history=[], slots=None) | changes


@pytest.mark.parametrize("path", ["/api/chat", "/api/chat/stream"])
@pytest.mark.parametrize(("token", "header", "exempt"), [
    ("secret", "secret", True), ("secret", "wrong", False),
    ("secret", None, False), ("", "", False),
])
@pytest.mark.parametrize(("message", "normal", "limited"), [
    ("백엔드 신입 추천", "조건을 바탕으로 찾은 공고예요.", "지금은 간단 모드로 검색 결과만 보여드려요."),
    ("안녕하세요", "안녕하세요! 어떤 직무를 찾고 계세요?",
     "지금은 사용량이 많아 잠시 후 다시 시도해 주세요."),
])
def test_budget_exemption(monkeypatch, path, token, header, exempt, message, normal, limited):
    monkeypatch.setenv("ADMIN_TOKEN", token)
    allow = Mock(return_value=False)
    monkeypatch.setattr(BudgetGuard, "allow", allow)
    monkeypatch.setattr("jobda.chat.service.hybrid_search", lambda *args: [Hit(1, 1.0)])
    db = Mock(spec=Session)
    db.get.return_value = Job(
        id=1, company="A", title="백엔드", source_url="https://site/1", body_status="text",
    )
    db.add.side_effect = lambda log: setattr(log, "id", 1)
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as client:
        response = client.post(path, json=request(message=message),
                               headers={"X-Budget-Exempt": header} if header is not None else {})
    assert response.status_code == 200
    if path.endswith("/stream"):
        data = response.text.split("event: done\ndata: ", 1)[1]
        answer = json.loads(data)["answer"]
    else:
        answer = response.json()["answer"]
    assert answer == (normal if exempt else limited)
    assert allow.call_count == (0 if exempt else 1)


def test_chat(client, add_job, db):
    from jobda.db.models import JobChunk
    from jobda.index.embedder import FakeEmbedder

    j = add_job()
    db.add(
        JobChunk(
            job_id=j.id,
            content="백엔드",
            chunk_type="summary",
            embedding=FakeEmbedder().embed(["백엔드"])[0],
            embed_model="fake",
        )
    )
    db.flush()
    response = client.post("/api/chat", json=request())
    assert response.status_code == 200
    body = response.json()
    assert body["jobs"][0]["id"] == j.id
    assert body["slots"]["job_category"] == "백엔드"
    assert body["jobs"][0]["d_day"] is None


def test_no_results_follow_up_is_returned_and_logged(client, db):
    from jobda.db.models import ChatLog

    body = client.post("/api/chat", json=request()).json()
    assert body["follow_up"] == "지역이나 경력 조건을 조금 넓혀 볼까요?"
    assert db.get(ChatLog, body["chat_log_id"]).answer == body["answer"] + "\n\n" + body["follow_up"]


def test_detail_includes_missing_body_status(client, add_job, db):
    job = add_job()
    job.body_status = "image_blocked"
    db.flush()
    data = client.get(f"/api/jobs/{job.id}").json()
    assert data["body_status"] == "image_blocked"
    assert data["source_url"] == job.source_url


@pytest.mark.parametrize(
    "changes",
    [
        {"session_id": "bad"},
        {"message": "x" * 1001},
        {"message": ""},
        {"history": [{"role": "user", "content": "a"}] * 21},
    ],
)
def test_validation(client, changes):
    assert client.post("/api/chat", json=request(**changes)).status_code == 422


def test_events_popular(client, add_job, db):
    a, b = add_job(), add_job()
    for job in (a, a, b):
        response = client.post(
            "/api/events",
            json={"session_id": str(uuid4()), "type": "impression", "job_id": job.id, "chat_log_id": None},
        )
        assert response.status_code == 204
    assert len(db.scalars(select(Event)).all()) == 3
    result = client.get("/api/jobs/popular").json()
    assert [r["id"] for r in result] == [a.id, b.id]
    assert result[0]["count"] == 2
    assert client.get(f"/api/jobs/{a.id}").status_code == 200
    assert client.get("/api/jobs/9999999").status_code == 404


def test_health(client):
    assert client.get("/api/health").json() == {"ok": True, "db": True}


@pytest.mark.parametrize(
    ("message", "route"),
    [
        ("추천 기준이 궁금해요", "faq"),
        ("신입 지원 서류는 무엇인가요?", "faq"),
        ("안녕하세요", "smalltalk"),
        ("로또 번호 알려줘", "out_of_scope"),
    ],
)
def test_fake_api_routes(client, message, route):
    response = client.post("/api/chat", json=request(message=message))
    assert response.status_code == 200
    assert response.json()["route"] == route


def test_chat_accepts_seen_job_ids_and_caps_them(client):
    assert client.post("/api/chat", json=request(seen_job_ids=[1] * 201)).status_code == 422
    assert client.post("/api/chat", json=request(seen_job_ids="x")).status_code == 422


def test_chat_stream_passes_seen_job_ids(client, monkeypatch):
    from jobda.chat.service import ChatService
    captured = {}
    real = ChatService.handle

    def spy(self, *args, **kwargs):
        captured.update(kwargs)
        return real(self, *args, **kwargs)

    monkeypatch.setattr(ChatService, "handle", spy)
    client.post("/api/chat/stream", json=request(seen_job_ids=[5, 6]))
    client.post("/api/chat", json=request(seen_job_ids=[7]))
    assert captured["seen_job_ids"] == [7]
