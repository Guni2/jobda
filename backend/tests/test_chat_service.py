from pathlib import Path

import pytest
from sqlalchemy import select

from jobda.chat.budget import BudgetGuard
from jobda.chat.faq import load_faq
from jobda.chat.router import RouteDecision
from jobda.chat.service import ChatService
from jobda.chat.slots import Slots, SlotsLLM
from jobda.db.models import ChatLog, JobChunk, PipelineRun, PipelineStepRun
from jobda.index.embedder import FakeEmbedder
from jobda.llm.fake import FakeLLM
from jobda.refine.regions import RegionNormalizer


class FixedRouter:
    def __init__(self, route="recommend"):
        self.selected = route

    def route(self, message, history):
        return RouteDecision(self.selected, 0.99, "fixed", 0)


@pytest.fixture
def make_svc(db):
    def make(route="recommend", searchable=True, ids=None, limit=2):
        calls = []

        def handler(system, user, schema):
            calls.append(schema.__name__)
            if schema.__name__ == "SlotsLLM":
                return SlotsLLM(
                    job_category="백엔드" if searchable else None,
                    location=None,
                    career_years=None,
                    skills=[],
                    employment_type=None, exclude_shown=False
                )
            if schema.__name__ == "AnswerOut":
                return schema.model_validate(
                    dict(no_match=False, answer_text="추천해요", job_ids=ids or [], reasons=[], follow_up="")
                )
            return schema.model_validate(dict(answer_text="안녕하세요."))

        service = ChatService(
            db,
            FixedRouter(route),
            FakeLLM(handler),
            FakeEmbedder(),
            RegionNormalizer.from_csv(
                Path("../data/ref/regions.csv"), Path("../data/ref/region_aliases.csv")
            ),
            BudgetGuard(db, limit),
        )
        return service, calls

    return make


@pytest.fixture
def indexed(db, add_job):
    job = add_job()
    db.add(
        JobChunk(
            job_id=job.id,
            content="백엔드",
            chunk_type="summary",
            embedding=FakeEmbedder().embed(["백엔드"])[0],
            embed_model="fake",
        )
    )
    db.flush()
    return job


def test_asks_back_without_job_or_skill(make_svc, monkeypatch):
    service, calls = make_svc(searchable=False)
    monkeypatch.setattr("jobda.chat.service.hybrid_search", lambda *a: pytest.fail("search called"))
    result = service.handle("s", "아무거나 추천해줘", [], None)
    assert result.answer == "어떤 직무나 기술을 찾으시는지 알려주시면 맞는 공고를 찾아볼게요."
    assert result.cards == []
    assert "AnswerOut" not in calls


def test_no_results_no_hallucination(make_svc):
    service, calls = make_svc()
    result = service.handle("s", "백엔드", [], None)
    assert result.answer == "조건에 맞는 공고를 찾지 못했어요."
    assert result.follow_up == "지역이나 경력 조건을 조금 넓혀 볼까요?"
    assert result.cards == []
    assert "AnswerOut" not in calls


def test_invented_id_dropped(make_svc, indexed, db):
    service, _ = make_svc(ids=[indexed.id, 99999, indexed.id])
    result = service.handle("s", "백엔드", [], None)
    assert [c.job.id for c in result.cards] == [indexed.id]
    log = db.get(ChatLog, result.chat_log_id)
    assert log.answer_job_ids == [indexed.id]


def test_budget_exceeded_cards_only(make_svc, indexed):
    service, calls = make_svc(limit=0)
    result = service.handle("s", "백엔드", [], None)
    assert result.answer == "지금은 간단 모드로 검색 결과만 보여드려요."
    assert 0 < len(result.cards) <= 5
    assert "AnswerOut" not in calls


def test_routes(make_svc, db):
    load_faq(db, Path("../data/faq/faq.yaml"), FakeEmbedder())
    for route in ("recommend", "faq", "smalltalk", "out_of_scope"):
        service, _ = make_svc(route=route)
        result = service.handle("s", "신입 지원 서류는 무엇인가요?", [], Slots())
        assert result.route == route
        assert result.answer
    assert len(db.scalars(select(ChatLog)).all()) == 4


def test_budget_ignores_pipeline(db):
    run = PipelineRun()
    db.add(run)
    db.flush()
    db.add(PipelineStepRun(run_id=run.id, step="refine", cost_usd=2))
    db.flush()
    assert BudgetGuard(db, 2).spent_today() == 0
    assert BudgetGuard(db, 2).allow()
