import json
from pathlib import Path

from jobda.chat.budget import BudgetGuard
from jobda.chat.service import ChatService
from jobda.db.models import JobChunk
from jobda.index.embedder import FakeEmbedder
from jobda.llm.fake import FakeLLM
from jobda.refine.regions import RegionNormalizer


def service(db, location):
    from test_chat_service import FixedRouter

    def handler(system, user, schema):
        if schema.__name__ == "SlotsLLM":
            return schema(job_category="백엔드", location=location, career_years=None,
                          skills=["Java"], employment_type=None, exclude_shown=False)
        facts = json.loads(user)["jobs"]
        assert "사용자 조건과 다른 점이 있으면" in system
        for job in facts:
            assert {"location_sido", "location_sigungu", "career_type", "career_min",
                    "career_max", "deadline", "employment_type"} <= job.keys()
        return schema(no_match=False, answer_text="공고의 실제 값을 확인하세요.",
                      job_ids=[j["id"] for j in facts], reasons=[], follow_up="")

    return ChatService(db, FixedRouter(), FakeLLM(handler), FakeEmbedder(),
                       RegionNormalizer.from_csv(Path("../data/ref/regions.csv"),
                                                 Path("../data/ref/region_aliases.csv")), BudgetGuard(db, 2))


def index(db, job):
    db.add(JobChunk(job_id=job.id, content="백엔드", chunk_type="summary",
                    embedding=FakeEmbedder().embed(["백엔드"])[0], embed_model="fake"))
    db.flush()


def test_region_filters_exclude_unknown_and_other_regions(db, add_job):
    unknown = add_job(location_sido=None, location_sigungu=None, required_skills=["Java"])
    other = add_job(location_sigungu="서초구", required_skills=["Java"])
    match = add_job(required_skills=["Python"])
    for job in (unknown, other, match):
        index(db, job)
    result = service(db, "강남").handle("s", "강남 백엔드", [], None)
    assert [c.job.id for c in result.cards] == [match.id]
    assert result.cards[0].matched_skills == []


def test_no_matching_region_is_stated_even_if_unknown_jobs_exist(db, add_job):
    index(db, add_job(location_sido=None, location_sigungu=None))
    result = service(db, "강남").handle("s", "강남 백엔드", [], None)
    assert "강남" in result.answer and "지역이 일치하는 공고를 찾지 못했어요" in result.answer
    assert result.cards == []


def test_unknown_requested_region_does_not_silently_remove_filter(db, add_job):
    index(db, add_job())
    result = service(db, "알수없는지역").handle("s", "알수없는지역 백엔드", [], None)
    assert "지역을 확인하지 못했어요" in result.answer
    assert result.cards == []


def test_ambiguous_district_and_city_only_followup(db, add_job):
    chat = service(db, "강서구")
    first = chat.handle("s", "자바 백엔드 관련 강서구 부근 공고 추천", [], None)
    assert "서울 강서구" in first.answer and "부산 강서구" in first.answer
    assert not first.cards
    for city in ("서울", "부산"):
        index(db, add_job(location_sido=city, location_sigungu="강서구", required_skills=["Java"]))
    second = chat.handle("s", "부산이요", [], first.slots)
    assert second.slots.location == "부산 강서구" and second.slots.skills == ["Java"]
    assert [c.job.location_sido for c in second.cards] == ["부산"]


def test_city_in_message_resolves_district_the_slot_llm_shortened(db, add_job):
    for city in ("서울", "부산"):
        index(db, add_job(location_sido=city, location_sigungu="강서구", required_skills=["Java"]))
    result = service(db, "강서구").handle("s", "서울 강서구 백엔드 공고도", [], None)
    assert result.slots.location == "서울 강서구"
    assert [c.job.location_sido for c in result.cards] == ["서울"]
