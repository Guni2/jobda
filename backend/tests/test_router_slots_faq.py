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
    assert load_faq(db, path, e) == 12
    assert load_faq(db, path, e) == 12
    item = search_faq(db, e, "신입 지원 서류는 무엇인가요?")
    assert item is not None
    assert "서류" in item.question
    assert search_faq(db, e, "양자역학 블랙홀") is None


class FixedEmbedder:
    dim = 1024

    def __init__(self, vector: list[float]) -> None:
        self.vector = vector

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self.vector for _ in texts]


def test_faq_near_tie_is_not_an_answer(db):
    from jobda.db.models import FaqItem

    x, y = [0.0] * 1024, [0.0] * 1024
    x[0], y[1] = 1.0, 1.0
    db.add_all([FaqItem(question="A", answer="a", tags=[], embedding=x),
                FaqItem(question="B", answer="b", tags=[], embedding=y)])
    db.flush()
    clear = search_faq(db, FixedEmbedder(x), "q")
    assert clear is not None and clear.question == "A"
    tie = [0.0] * 1024
    tie[0], tie[1] = 1.0, 0.95  # cosine 0.73 vs 0.69: close to both, clearly neither
    assert search_faq(db, FixedEmbedder(tie), "q") is None
