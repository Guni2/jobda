"""Follow-up turns: excluding shown postings, changing conditions, matching answer and cards."""

import json
from pathlib import Path

from jobda.chat.budget import BudgetGuard
from jobda.chat.router import RouteDecision
from jobda.chat.service import ChatService
from jobda.chat.slots import Slots, SlotsLLM, extract_turn
from jobda.db.models import JobChunk
from jobda.index.embedder import FakeEmbedder
from jobda.llm.fake import FakeLLM
from jobda.refine.regions import RegionNormalizer


class _Router:
    def route(self, message, history):
        return RouteDecision("recommend", 0.99, "fixed", 0)


def _slots(exclude=False, job="백엔드", skills=None):
    return SlotsLLM(
        job_category=job,
        location=None,
        career_years=None,
        skills=skills or [],
        employment_type=None,
        exclude_shown=exclude,
    )


def _service(db, slots_out, payloads, answer_ids=None):
    def handler(system, user, schema):
        if schema.__name__ == "SlotsLLM":
            return slots_out
        payload = json.loads(user)
        payloads.append(payload)
        ids = answer_ids if answer_ids is not None else [j["id"] for j in payload["jobs"]]
        return schema.model_validate(
            dict(no_match=False, answer_text="찾았어요", job_ids=ids, reasons=[], follow_up="")
        )

    return ChatService(
        db,
        _Router(),
        FakeLLM(handler),
        FakeEmbedder(),
        RegionNormalizer.from_csv(Path("../data/ref/regions.csv"), Path("../data/ref/region_aliases.csv")),
        BudgetGuard(db, 2),
    )


def _indexed(db, add_job, n, **kw):
    jobs = []
    for i in range(n):
        job = add_job(title=f"백엔드 {i}", **kw)
        db.add(
            JobChunk(
                job_id=job.id,
                content="백엔드",
                chunk_type="summary",
                embedding=FakeEmbedder().embed(["백엔드"])[0],
                embed_model="fake",
            )
        )
        jobs.append(job)
    db.flush()
    return jobs


def test_exclude_shown_drops_previously_shown_jobs(db, add_job):
    a, b, c = _indexed(db, add_job, 3)
    payloads: list[dict] = []
    result = _service(db, _slots(exclude=True), payloads).handle(
        "s",
        "방금 보여준 공고 제외하고 다른 공고",
        [],
        Slots(job_category="백엔드"),
        seen_job_ids=[a.id, b.id],
    )
    assert [card.job.id for card in result.cards] == [c.id]
    assert [j["id"] for j in payloads[0]["jobs"]] == [c.id]


def test_exclude_shown_with_nothing_new_says_so(db, add_job):
    a, b = _indexed(db, add_job, 2)
    payloads: list[dict] = []
    result = _service(db, _slots(exclude=True), payloads).handle(
        "s", "다른 공고 보여줘", [], Slots(job_category="백엔드"), seen_job_ids=[a.id, b.id]
    )
    assert result.cards == []
    assert "아직 보여드리지 않은" in result.answer
    assert payloads == []


def test_seen_jobs_stay_when_user_did_not_ask_to_exclude(db, add_job):
    a, b = _indexed(db, add_job, 2)
    result = _service(db, _slots(exclude=False), []).handle("s", "백엔드 공고", [], None, seen_job_ids=[a.id])
    assert {card.job.id for card in result.cards} == {a.id, b.id}


def test_answer_payload_lists_jobs_that_must_be_included(db, add_job):
    java = _indexed(db, add_job, 1, required_skills=["Java"])[0]
    other = _indexed(db, add_job, 1, required_skills=["Go"])[0]
    payloads: list[dict] = []
    result = _service(db, _slots(skills=["Java"]), payloads, answer_ids=[]).handle(
        "s", "자바 백엔드", [], None
    )
    assert payloads[0]["must_include_ids"] == [java.id]
    assert [card.job.id for card in result.cards] == [java.id]
    assert other.id not in payloads[0]["must_include_ids"]


def test_extract_turn_sends_history_and_lets_new_job_replace_old():
    seen: list[str] = []

    def handler(system, user, schema):
        seen.append(user)
        return _slots(job="풀스택", exclude=False)

    history = [
        {"role": "user", "content": "자바 백엔드 4년차"},
        {"role": "assistant", "content": "3건 찾았어요"},
    ]
    slots, exclude = extract_turn(
        FakeLLM(handler),
        "풀스택으로 보여줘",
        Slots(job_category="백엔드", skills=["Java"], career_years=4),
        history,
    )
    assert slots.job_category == "풀스택"
    assert slots.skills == ["Java"] and slots.career_years == 4
    assert exclude is False
    assert json.loads(seen[0])["history"] == history
