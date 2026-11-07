"""Answer text streams to the client as it is generated."""
import json
from types import SimpleNamespace
from uuid import uuid4

from pydantic import BaseModel, ConfigDict

from jobda.db.models import JobChunk
from jobda.index.embedder import FakeEmbedder
from jobda.llm.base import structured_streaming
from jobda.llm.fake import FakeLLM
from jobda.llm.openai_client import OpenAIClient, partial_string


class Out(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer_text: str
    job_ids: list[int]


def test_non_streaming_client_still_emits_text_in_pieces():
    llm = FakeLLM(lambda s, u, schema: schema(answer_text="안녕하세요 반가워요", job_ids=[1]))
    pieces: list[str] = []
    result = structured_streaming(llm, "sys", "user", Out, "answer_text", pieces.append)
    assert "".join(pieces) == "안녕하세요 반가워요"
    assert len(pieces) > 1
    assert result.value.job_ids == [1]


class _Stream:
    def __init__(self, snapshots, final):
        self.snapshots, self.final = snapshots, final

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def __iter__(self):
        for snap in self.snapshots:
            # The SDK leaves `parsed` empty until a string closes; only the raw snapshot grows.
            yield SimpleNamespace(type="content.delta", parsed={}, snapshot=snap)

    def get_final_completion(self):
        message = SimpleNamespace(refusal=None, parsed=self.final)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], model="gpt-test",
                               usage=SimpleNamespace(prompt_tokens=1000, completion_tokens=100))


def test_openai_stream_emits_only_new_answer_text():
    final = Out(answer_text="공고 3건을\n찾았어요.", job_ids=[7])
    snapshots = [
        r'{"answer',
        r'{"answer_text": "공고',
        '{"answer_text": "공고 3건을\\',  # escape cut off mid-way
        r'{"answer_text": "공고 3건을\n찾',
        r'{"answer_text": "공고 3건을\n찾았어요.", "job_ids": [',
        r'{"answer_text": "공고 3건을\n찾았어요.", "job_ids": [7]}',
    ]
    calls = {}

    def stream(**kwargs):
        calls.update(kwargs)
        return _Stream(snapshots, final)

    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(stream=stream)))
    client = OpenAIClient("k", "gpt-test", 2.5, 10.0, client=fake)
    pieces: list[str] = []
    result = client.structured_stream("sys", "user", Out, "answer_text", pieces.append)
    assert pieces == ["공고", " 3건을", "\n찾", "았어요."]
    assert result.value == final
    assert calls["response_format"] is Out
    assert round(result.cost_usd, 6) == round((1000 * 2.5 + 100 * 10.0) / 1e6, 6)


def test_partial_string_reads_unfinished_json_value():
    assert partial_string(r'{"answer_text": "안녕\n하', "answer_text") == "안녕\n하"
    assert partial_string(r'{"answer_text": "따옴표 \"', "answer_text") == '따옴표 "'
    assert partial_string(r'{"answer_text": "끝\u00', "answer_text") == "끝"
    assert partial_string(r'{"answer_text": "글자', "answer_text") == "글자"
    assert partial_string(r'{"answer_te', "answer_text") == ""
    assert partial_string(r'{"answer_text": "완료", "x": "y"}', "answer_text") == "완료"


def _events(body: str):
    out = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines() if ": " in line)
        out.append((lines["event"], json.loads(lines["data"])))
    return out


def test_stream_endpoint_sends_deltas_then_done(client, add_job, db):
    job = add_job()
    db.add(JobChunk(job_id=job.id, content="백엔드", chunk_type="summary",
                    embedding=FakeEmbedder().embed(["백엔드"])[0], embed_model="fake"))
    db.flush()
    response = client.post("/api/chat/stream", json=dict(
        session_id=str(uuid4()), message="백엔드 신입 추천", history=[], slots=None))
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = _events(response.text)
    deltas = [d["text"] for e, d in events if e == "delta"]
    done = [d for e, d in events if e == "done"]
    assert deltas and len(done) == 1
    assert "".join(deltas) == done[0]["answer"]
    assert done[0]["jobs"][0]["id"] == job.id
    assert done[0]["chat_log_id"] > 0
