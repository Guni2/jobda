"""Skills are OR-matched, and the answer reads as plain conversational text."""
from pathlib import Path

from jobda.chat.budget import BudgetGuard
from jobda.chat.router import RouteDecision
from jobda.chat.service import ChatService, clean_answer
from jobda.chat.slots import SlotsLLM
from jobda.db.models import JobChunk
from jobda.index.embedder import FakeEmbedder
from jobda.llm.fake import FakeLLM
from jobda.refine.regions import RegionNormalizer


class _Router:
    def route(self, message, history):
        return RouteDecision("recommend", 0.99, "fixed", 0)


def _service(db, answer_ids, prompts):
    def handler(system, user, schema):
        if schema.__name__ == "SlotsLLM":
            return SlotsLLM(job_category="백엔드", location=None, career_years=None,
                            skills=["Java", "Python"], employment_type=None, exclude_shown=False)
        prompts.append(system)
        return schema.model_validate(
            dict(no_match=False, answer_text="**추천**해요", job_ids=answer_ids, reasons=[], follow_up="")
        )

    return ChatService(
        db, _Router(), FakeLLM(handler), FakeEmbedder(),
        RegionNormalizer.from_csv(Path("../data/ref/regions.csv"), Path("../data/ref/region_aliases.csv")),
        BudgetGuard(db, 2),
    )


def _index(db, job, text):
    db.add(JobChunk(job_id=job.id, content=text, chunk_type="summary",
                    embedding=FakeEmbedder().embed([text])[0], embed_model="fake"))


def test_job_matching_any_requested_skill_gets_a_card(db, add_job):
    java = add_job(title="Java 백엔드", required_skills=["JAVA", "Spring"])
    python = add_job(title="Python 백엔드", required_skills=["python", "Django"])
    _index(db, java, "Java 백엔드")
    _index(db, python, "Python 백엔드")
    db.flush()
    prompts: list[str] = []
    # The LLM picked only the Java job, as if both skills were required.
    result = _service(db, [java.id], prompts).handle("s", "자바 파이썬 백엔드", [], None)
    ids = [c.job.id for c in result.cards]
    assert java.id in ids and python.id in ids
    python_card = next(c for c in result.cards if c.job.id == python.id)
    assert python_card.matched_skills == ["python"]


def test_answer_prompt_states_or_semantics_and_plain_style(db, add_job):
    job = add_job(required_skills=["Java"])
    _index(db, job, "백엔드")
    db.flush()
    prompts: list[str] = []
    result = _service(db, [job.id], prompts).handle("s", "자바 파이썬 백엔드", [], None)
    assert "하나라도" in prompts[0]
    assert "마크다운" in prompts[0] and "굵게" in prompts[0]
    assert result.answer == "**추천**해요"


def test_clean_answer_keeps_markdown_but_drops_headings():
    raw = "## 결과\n**3건**을 찾았어요.\n\n\n\n- **위쉬정보기술** — Java\n"
    assert clean_answer(raw) == "결과\n**3건**을 찾았어요.\n\n- **위쉬정보기술** — Java"


def test_answer_prompt_asks_a_tailored_closing_question(db, add_job):
    job = add_job(required_skills=["Java"])
    _index(db, job, "백엔드")
    db.flush()
    prompts: list[str] = []
    _service(db, [job.id], prompts).handle("s", "자바 백엔드", [], None)
    assert "찾아드릴까요?" in prompts[0]
    assert "이미 말한 조건" in prompts[0]
    assert "경력 연차를 알려주시면" not in prompts[0]


def test_slot_prompt_keeps_broad_job_words():
    from jobda.chat.slots import Slots, extract_slots
    seen: list[str] = []

    def handler(system, user, schema):
        seen.append(system)
        return SlotsLLM(job_category="개발자", location="구로", career_years=None, skills=[],
                        employment_type=None, exclude_shown=False)

    extract_slots(FakeLLM(handler), "구로 경력 개발자", Slots())
    assert "개발자" in seen[0] and "job_category" in seen[0]
