from pathlib import Path

from jobda.chat.faq import load_faq, search_faq
from jobda.chat.router import LLMRouter, RouteOut
from jobda.chat.slots import Slots, SlotsLLM, extract_slots
from jobda.index.embedder import FakeEmbedder
from jobda.llm.fake import FakeLLM


def test_router():
    r = LLMRouter(FakeLLM(lambda *args: RouteOut(route="recommend", confidence=0.9))).route("추천", [])
    assert (r.route, r.confidence, r.router_name) == ("recommend", 0.9, "llm")


def test_slots_accumulate():
    responses = iter(
        [
            SlotsLLM(
                job_category=None,
                location="강남",
                career_years=None,
                skills=["Python"],
                employment_type=None,
                exclude_shown=False,
            ),
            SlotsLLM(
                job_category="백엔드",
                location=None,
                career_years=0,
                skills=["SQL", "Python"],
                employment_type=None,
                exclude_shown=False,
            ),
        ]
    )
    llm = FakeLLM(lambda *args: next(responses))
    first = extract_slots(llm, "강남", Slots())
    second = extract_slots(llm, "백엔드 신입", first)
    assert (second.location, second.job_category, second.career_years) == ("강남", "백엔드", 0)
    assert second.skills == ["Python", "SQL"]
    assert second.is_searchable()
    assert not Slots().is_searchable()
    s = SlotsLLM.model_json_schema()
    assert set(s["required"]) == set(s["properties"])


def test_faq(db):
    e = FakeEmbedder()
    path = Path("../data/faq/faq.yaml")
    assert load_faq(db, path, e) == 5
    assert load_faq(db, path, e) == 5
    item = search_faq(db, e, "신입 지원 서류는 무엇인가요?")
    assert item is not None
    assert "서류" in item.question
    assert search_faq(db, e, "양자역학 블랙홀") is None
