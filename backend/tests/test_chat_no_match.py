import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from jobda.chat.budget import BudgetGuard
from jobda.chat.router import RouteDecision
from jobda.chat.service import AnswerOut, ChatService
from jobda.chat.slots import SlotsLLM
from jobda.db.models import ChatLog
from jobda.llm.fake import FakeLLM
from jobda.refine.regions import RegionNormalizer


@pytest.mark.parametrize(('no_match', 'skills', 'expected'), [
    (True, [], []),
    (True, ['Java'], [0]),
    (False, [], [0, 1]),
])
def test_no_match_card_selection(db, add_job, monkeypatch, no_match, skills, expected):
    jobs = [add_job(title='Java 웹프로그래머', required_skills=['Java']),
            add_job(title='Python 개발자', required_skills=['Python'])]
    payloads = []

    def handler(system, user, schema):
        if schema is SlotsLLM:
            return schema(job_category='영상 모션그래픽', location=None, career_years=0,
                          skills=skills, employment_type=None, exclude_shown=False)
        payloads.append(json.loads(user))
        # Deliberately inconsistent IDs: the server must honor no_match.
        return schema(answer_text='맞는 공고는 아직 없어요.', no_match=no_match,
                      job_ids=[j.id for j in jobs], reasons=[], follow_up="")

    monkeypatch.setattr('jobda.chat.service.hybrid_search',
                        lambda *args: [SimpleNamespace(job_id=j.id) for j in jobs])
    router = SimpleNamespace(route=lambda *args: RouteDecision('recommend', 1, 'fixed', 0))
    regions = RegionNormalizer.from_csv(
        Path('../data/ref/regions.csv'), Path('../data/ref/region_aliases.csv'))
    service = ChatService(db, router, FakeLLM(handler), None, regions, BudgetGuard(db, 2))
    pieces = []
    result = service.handle('no-match', '영상 모션그래픽 신입 채용 공고 찾아줘', [], None,
                            on_text=pieces.append)
    expected_ids = [jobs[i].id for i in expected]
    assert [card.job.id for card in result.cards] == expected_ids
    assert db.get(ChatLog, result.chat_log_id).answer_job_ids == expected_ids
    assert ''.join(pieces) == result.answer
    scope = payloads[0]['service_scope']
    assert scope == '사람인·잡코리아에서 수집한 전 직종 채용공고(서울 전 지역 우선 수집)'


def test_no_match_is_required():
    with pytest.raises(ValidationError):
        AnswerOut(answer_text='결과', job_ids=[], reasons=[], follow_up="")


@pytest.mark.parametrize("region,has_hits,show_notice", [
    ("부산", True, True), ("대전", False, True), ("서울", False, False), ("강서구", False, False)
])
def test_seoul_coverage_in_answer_and_history(db, add_job, monkeypatch, region, has_hits, show_notice):
    job = add_job(location_sido=region) if has_hits else None
    def search(db, embedder, query, skills, filters):
        assert filters.sido == region
        return [SimpleNamespace(job_id=job.id)] if job else []
    monkeypatch.setattr("jobda.chat.service.hybrid_search", search)
    def respond(system, user, schema):
        if schema is SlotsLLM:
            return schema(job_category="회계", location=region, career_years=None, skills=[],
                          employment_type=None, exclude_shown=False)
        return schema(
            answer_text="공고를 확인했어요.", no_match=False, job_ids=[job.id], reasons=[], follow_up=""
        )

    router = SimpleNamespace(route=lambda *args: RouteDecision("recommend", 1, "fixed", 0))
    regions = RegionNormalizer.from_csv(
        Path("../data/ref/regions.csv"), Path("../data/ref/region_aliases.csv")
    )
    service = ChatService(db, router, FakeLLM(respond), None, regions, BudgetGuard(db, 2))
    pieces = []
    result = service.handle("coverage", f"{region} 회계 공고 추천해줘", [], None, on_text=pieces.append)
    assert ("서울 전 지역 공고를 우선 수집" in result.answer) == show_notice
    assert "".join(pieces) == result.answer
    assert db.get(ChatLog, result.chat_log_id).answer == "\n\n".join(
        filter(None, [result.answer, result.follow_up])
    )
