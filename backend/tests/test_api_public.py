from uuid import uuid4

import pytest
from sqlalchemy import select

from jobda.db.models import Event


def request(**changes):
    return dict(session_id=str(uuid4()), message="백엔드 신입 추천", history=[], slots=None) | changes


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
