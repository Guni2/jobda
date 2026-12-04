"""Assert the real OpenAI adapter's request, rather than trusting FakeLLM prose."""

import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from jobda.api.schemas import card_view
from jobda.chat.budget import BudgetGuard
from jobda.chat.router import RouteDecision
from jobda.chat.service import AnswerOut, ChatService, JobCardData
from jobda.chat.slots import Slots, SlotsLLM, extract_slots
from jobda.llm.openai_client import OpenAIClient
from jobda.refine.regions import RegionNormalizer


def recording_client(respond):
    calls = []

    def parse(**kwargs):
        calls.append(kwargs)
        value = respond(kwargs["response_format"])
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(refusal=None, parsed=value))],
            usage=None,
            model="test",
        )

    class _Stream:
        def __init__(self, completion):
            self.completion = completion

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def __iter__(self):
            return iter(())

        def get_final_completion(self):
            return self.completion

    def stream(**kwargs):
        kwargs.pop("stream_options", None)
        return _Stream(parse(**kwargs))

    sdk = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(parse=parse, stream=stream)))
    return OpenAIClient("unused", "test", 0, 0, client=sdk), calls


def test_slot_request_preserves_korean_place_names():
    llm, calls = recording_client(
        lambda schema: schema(
            job_category="백엔드",
            location="강남",
            career_years=0,
            skills=[],
            employment_type=None,
            exclude_shown=False,
        )
    )
    result = extract_slots(llm, "강남 백엔드 신입 공고 추천해줘", Slots())
    system = calls[0]["messages"][0]["content"]
    description = (
        calls[0]["response_format"].model_json_schema()["properties"]["location"].get("description", "")
    )
    assert "사용자가 쓴 한국어 지명 그대로" in system
    assert "영문으로 번역하지" in system
    assert "한국어 지명 그대로" in description
    assert result.location == "강남"


@pytest.mark.parametrize("known", [False, True])
def test_answer_request_contains_posting_facts_and_missing_data_rules(db, add_job, monkeypatch, known):
    job = add_job(
        location_sido="서울" if known else None,
        location_sigungu="강남구" if known else None,
        career_type="신입" if known else None,
        deadline=date(2099, 12, 31) if known else None,
        body_status="text" if known else "image_blocked",
    )

    def respond(schema):
        if schema is SlotsLLM:
            return schema(
                job_category="백엔드",
                location="강남",
                career_years=0,
                skills=[],
                employment_type=None,
                exclude_shown=False,
            )
        assert schema is AnswerOut
        return schema(
            no_match=False, answer_text="공고를 확인했어요.", job_ids=[job.id], reasons=[], follow_up=""
        )

    llm, calls = recording_client(respond)
    router = SimpleNamespace(route=lambda *args: RouteDecision("recommend", 1, "fixed", 0))
    monkeypatch.setattr("jobda.chat.service.hybrid_search", lambda *args: [SimpleNamespace(job_id=job.id)])
    regions = RegionNormalizer.from_csv(
        Path("../data/ref/regions.csv"), Path("../data/ref/region_aliases.csv")
    )
    svc = ChatService(db, router, llm, None, regions, BudgetGuard(db, 2))
    result = svc.handle("grounding-check", "강남 백엔드 신입 공고 추천해줘", [], None)
    system, user = calls[-1]["messages"]
    facts = json.loads(user["content"])["jobs"][0]
    assert facts["location_sido"] == ("서울" if known else None)
    assert facts["location_sigungu"] == ("강남구" if known else None)
    assert facts["career_type"] == ("신입" if known else None)
    assert facts["deadline"] == ("2099-12-31" if known else None)
    assert facts["body_status"] == ("text" if known else "image_blocked")
    assert "공고 데이터에 없는 지역·경력·마감·업무는 말하지" in system["content"]
    assert "지역 미기재" in system["content"]
    assert "사용자 조건과 다른 점이 있으면" in system["content"]
    assert "reasons" in system["content"]
    assert [c.job.id for c in result.cards] == [job.id]


def test_card_labels_missing_region_without_using_requested_location(add_job):
    job = add_job(location_sido=None, location_sigungu=None)
    assert card_view(JobCardData(job, "", [])).location == "지역 정보 없음"
