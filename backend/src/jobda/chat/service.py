import json
import re
import time
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from jobda.chat.budget import BudgetGuard
from jobda.chat.faq import search_faq
from jobda.chat.guard import filter_answer_ids
from jobda.chat.router import Route, Router
from jobda.chat.router.base import RouteDecision
from jobda.chat.slots import Slots, extract_turn
from jobda.db.models import ChatLog, Job
from jobda.index.embedder import Embedder
from jobda.llm.base import LLMClient, TextSink, structured_streaming
from jobda.refine.refiner import _TrackedClient
from jobda.refine.regions import RegionNormalizer
from jobda.search.filters import SearchFilters
from jobda.search.hybrid import hybrid_search


class ReasonOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job_id: int
    reason: str


class AnswerOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer_text: str
    follow_up: str
    no_match: bool
    job_ids: list[int]
    reasons: list[ReasonOut]


SERVICE_SCOPE = "사람인·잡코리아에서 수집한 전 직종 채용공고(서울 전 지역 우선 수집)"

REGIONAL_NOTICE = (
    "현재 잡다는 서울 전 지역 공고를 우선 수집하고 있어요. "
    "다른 지역은 추천할 수 있는 공고가 적을 수 있어요."
)

ANSWER_PROMPT = (
    "당신은 채용공고 추천 서비스 '잡다'의 상담원입니다. 제공된 공고만 근거로 추천하세요. "
    "[선택 기준] 사용자가 말한 기술은 OR 조건입니다. 기술 중 하나라도 맞거나 직무가 관련되면 "
    "추천에 포함하세요. 모든 기술을 동시에 요구하지 마세요. job_ids와 reasons에는 제공된 ID만 쓰세요. "
    "must_include_ids는 반드시 job_ids에 넣으세요. 요약의 공고 수는 job_ids와 일치해야 합니다. "
    "[문장] '사용자가'·'사용자님'·'당신'처럼 부르지 말고, 사용자의 관심사를 추측하지 마세요. "
    "사용자가 요청한 조건은 requested_conditions에 있는 값뿐입니다. 거기 없는 지역·조건을 "
    "사용자가 요청했다고 말하지 마세요. "
    "[사실] 공고 데이터에 없는 지역·경력·마감·업무는 말하지 마세요. 값이 비어 있으면 추정하지 말고 "
    "'지역 미기재'처럼 짧게 밝히세요. 사용자 조건과 다른 점이 있으면 솔직하게 말하세요. "
    "body_status가 image_blocked나 empty면 본문은 원문에서 확인해야 한다고 알려주세요. "
    "한국어로 친근한 존댓말을 쓰세요. 제목·표·코드블록은 쓰지 마세요. "
    "[answer_text] 찾은 결과를 한두 문장으로 요약하고 핵심어(건수·지역·기술)를 **굵게** 표시하세요. "
    "공고별 글머리표와 제안 질문은 쓰지 마세요. "
    "[reasons] 선택한 공고마다 조건과 맞는 점과 다른 점을 공고 사실만 근거로 한두 문장으로 쓰세요. "
    "카드에 제목이 보이므로 reason에 공고 제목이나 회사명을 다시 쓰지 마세요. "
    "정보가 비어 있으면 해당 공고의 reason에 세부 조건은 원문에서 확인해 달라고 짧게 쓰세요. 마크다운 금지. "
    "[follow_up] 다음 대화를 이끄는 제안 질문 한 문장만 쓰세요. "
    "제안 질문은 requested_conditions와 찾은 공고를 보고 "
    "이번 대화에 맞게 직접 만드세요. 사용자가 이미 말한 조건(지역·경력·기술·직무)을 다시 묻지 말고, "
    "아직 말하지 않은 기술·직무 조건으로 좁히거나 인접한 기술·직무로 넓히는 제안을 하세요. "
    "형식은 '~도 찾아드릴까요?' 또는 '~로 좁혀 볼까요?'처럼 상담원이 제안하는 말투입니다. "
    "[일치 없음] 제공된 공고 중 요청 직무·기술과 실제로 맞는 공고가 하나도 없으면 "
    "no_match=true, job_ids=[], reasons=[]로 두세요. 맞는 공고가 있으면 no_match=false입니다. "
    "요청 직무와 다른 직무의 공고를 대안으로 추천하지 마세요. "
    "맞는 공고가 없을 때는 위 목록 구성 대신 answer_text에 service_scope를 근거로 "
    "왜 없는지 한두 문장으로 솔직하게 설명하세요. 글머리표 목록은 쓰지 마세요. "
    "follow_up에는 요청 직무와 관련된 경력·고용형태 등 조건을 조정하는 질문 하나만 쓰세요. "
    "모든 경우에 requested_conditions에 없는 지역을 제안하거나 언급하지 마세요."
)

_HEADING = re.compile(r"^#+\s*", re.MULTILINE)


def clean_answer(text: str) -> str:
    """Keep the markdown the chat bubble renders, minus headings and runs of blank lines."""
    return re.sub(r"\n{3,}", "\n\n", _HEADING.sub("", text)).strip()


_COUNT = re.compile(r"\d+(?=\s*(?:개|건|곳))")


def fix_count(text: str, count: int) -> str:
    """The summary must state the number of cards shown, not how many jobs the LLM was given."""
    return _COUNT.sub(str(count), text)


def plain_reason(text: str) -> str:
    """Reasons render as plain text, so drop markdown emphasis the LLM may add anyway."""
    return re.sub(r"\*\*|__|`", "", text).strip()


def _matched_skills(job: Job, wanted: list[str]) -> list[str]:
    lowered = {w.casefold() for w in wanted}
    return [s for s in (job.required_skills or []) if s.casefold() in lowered]


class SmalltalkOut(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer_text: str


@dataclass
class JobCardData:
    job: Job
    reason: str
    matched_skills: list[str]


@dataclass
class ChatResult:
    answer: str
    route: Route
    slots: Slots
    cards: list[JobCardData]
    chat_log_id: int
    follow_up: str = ""


class ChatService:
    def __init__(
        self,
        db: Session,
        router: Router,
        llm: LLMClient,
        embedder: Embedder,
        regions: RegionNormalizer,
        budget: BudgetGuard,
    ):
        self.db, self.embedder, self.regions, self.budget = db, embedder, regions, budget
        self.llm = _TrackedClient(llm)
        self.router = router

    def handle(
        self, session_id: str, message: str, history: list[dict[str, Any]], prev_slots: Slots | None,
        on_text: TextSink | None = None, seen_job_ids: list[int] | None = None, actor: str | None = None,
        budget_exempt: bool = False,
    ) -> ChatResult:
        streamed = [False]

        def sink(piece: str) -> None:
            streamed[0] = True
            if on_text is not None:
                on_text(piece)

        started = time.monotonic()
        self.llm.cost, self.llm.latency = 0.0, 0
        slots = prev_slots or Slots()
        reply = re.sub(r"(?:으로요|이요|에요|예요|요)?[.!?\s]*$", "", message.strip())
        choices = self.regions.ambiguous_locations(slots.location or "")
        matches = [f"{city} {district}" for city, district in choices
                   if reply in (city, f"{city} {district}", city + "시")]
        if len(matches) == 1:
            decision = RouteDecision("recommend", 1.0, "region_choice", 0)
            slots = slots.model_copy(update={"location": matches[0]})
        else:
            decision = self.router.route(message, history)
        cards: list[JobCardData] = []
        retrieved: list[int] = []
        times: dict[str, int] = {"route": decision.latency_ms}
        follow_up = ""
        notice = ""
        if decision.route == "recommend":
            t = time.monotonic()
            exclude_shown = False
            if len(matches) != 1:
                slots, exclude_shown = extract_turn(self.llm, message, slots, history)
            seen = set(seen_job_ids or []) if exclude_shown else set()
            times["slots"] = int((time.monotonic() - t) * 1000)
            sido, sigungu = self.regions.normalize(slots.location or "")
            # The slot LLM can drop the city ("서울 강서구" -> "강서구"); trust the user's own words.
            if slots.location and not (sido or sigungu):
                said = self.regions.normalize(message)
                if said in self.regions.ambiguous_locations(slots.location):
                    sido, sigungu = said
                    slots = slots.model_copy(update={"location": f"{sido} {sigungu}"})
            if sido and sido != "서울":
                notice = REGIONAL_NOTICE
                if on_text is not None:
                    on_text(notice + "\n\n")
            if not slots.is_searchable():
                answer = "어떤 직무나 기술을 찾으시는지 알려주시면 맞는 공고를 찾아볼게요."
            else:
                filters = SearchFilters(sido, sigungu, slots.career_years, slots.employment_type)
                t = time.monotonic()
                hits = hybrid_search(
                    self.db,
                    self.embedder,
                    " ".join(filter(None, [slots.job_category, *slots.skills])),
                    slots.skills,
                    filters,
                ) if not slots.location or sido or sigungu else []
                times["search"] = int((time.monotonic() - t) * 1000)
                retrieved = [h.job_id for h in hits]
                fresh = [h for h in hits if h.job_id not in seen]
                jobs = [job for h in fresh[:5] if (job := self.db.get(Job, h.job_id)) is not None]
                must_include = [j.id for j in jobs if _matched_skills(j, slots.skills)]
                reasons: dict[int, str] = {}
                if not jobs:
                    if seen and hits:
                        answer = "이번 조건에서 아직 보여드리지 않은 공고는 없어요."
                        follow_up = "지역이나 기술 조건을 바꿔서 다시 찾아볼까요?"
                    elif slots.location and not (sido or sigungu):
                        choices = self.regions.ambiguous_locations(slots.location)
                        if choices:
                            options = ", ".join(f"{city} {district}" for city, district in choices)
                            answer = f"{options} 중 어느 지역에서 찾으세요?"
                        else:
                            answer = "요청하신 지역을 확인하지 못했어요. 시도나 시군구 이름을 알려주세요."
                    elif slots.location:
                        answer = f"요청 조건에서 {slots.location} 지역이 일치하는 공고를 찾지 못했어요."
                        follow_up = "지역이나 경력 조건을 조금 넓혀 볼까요?"
                    else:
                        answer = "조건에 맞는 공고를 찾지 못했어요."
                        follow_up = "지역이나 경력 조건을 조금 넓혀 볼까요?"
                    selected = []
                elif not budget_exempt and not self.budget.allow():
                    answer, selected = "지금은 간단 모드로 검색 결과만 보여드려요.", [j.id for j in jobs]
                else:
                    t = time.monotonic()
                    out = structured_streaming(
                        self.llm,
                        ANSWER_PROMPT,
                        json.dumps(
                            {
                                "message": message,
                                "service_scope": SERVICE_SCOPE,
                                "requested_conditions": slots.model_dump(),
                                "must_include_ids": must_include,
                                "jobs": [
                                    {
                                        "id": j.id,
                                        "company": j.company,
                                        "title": j.title,
                                        "location_sido": j.location_sido,
                                        "location_sigungu": j.location_sigungu,
                                        "career_type": j.career_type,
                                        "career_min": j.career_min,
                                        "career_max": j.career_max,
                                        "employment_type": j.employment_type,
                                        "deadline": j.deadline.isoformat() if j.deadline else None,
                                        "body_status": j.body_status,
                                        "skills": j.required_skills,
                                        "responsibilities": j.responsibilities,
                                    }
                                    for j in jobs
                                ],
                            },
                            ensure_ascii=False,
                        ),
                        AnswerOut,
                        "answer_text",
                        sink,
                    ).value
                    answer = clean_answer(out.answer_text)
                    follow_up = out.follow_up.strip()
                    chosen = set() if out.no_match else set(
                        filter_answer_ids(out.job_ids, [j.id for j in jobs])
                    )
                    # Skills are OR conditions: a job sharing any requested skill keeps its card
                    # even when the LLM read the request as "all skills required".
                    chosen |= set(must_include)
                    selected = [j.id for j in jobs if j.id in chosen][:5]
                    reasons = {r.job_id: plain_reason(r.reason) for r in out.reasons if r.job_id in selected}
                    if selected:
                        answer = fix_count(answer, len(selected))
                    times["answer"] = int((time.monotonic() - t) * 1000)
                by_id = {j.id: j for j in jobs}
                cards = [
                    JobCardData(
                        by_id[i],
                        reasons.get(i, ""),
                        _matched_skills(by_id[i], slots.skills),
                    )
                    for i in selected
                ]
        elif not budget_exempt and not self.budget.allow():
            answer = "지금은 사용량이 많아 잠시 후 다시 시도해 주세요."
        elif decision.route == "faq":
            region_text = re.sub(r"(?:에서도|에서는|에서|에도|도|은|는|에)(?=[\s?!.,]|$)", " ", message)
            faq_sido, _ = self.regions.normalize(region_text)
            if faq_sido and faq_sido != "서울":
                notice = REGIONAL_NOTICE
                if on_text is not None:
                    on_text(notice + "\n\n")
            faq = search_faq(self.db, self.embedder, message)
            answer = faq.answer if faq else (
                "그 질문에 맞는 안내는 아직 준비되지 않았어요. "
                "찾는 직무나 기술, 지역을 말씀해 주시면 맞는 공고를 찾아 드릴게요."
            )
        elif decision.route == "smalltalk":
            answer = structured_streaming(
                self.llm,
                "당신은 채용공고 추천 서비스 잡다입니다. 이 정체성을 밝히고, "
                "지역·직무·경력·기술로 공고 추천과 서비스 안내를 할 수 있다고 "
                "한국어로 짧게 안내하세요. 서비스 안내도 가능하다는 말을 포함하세요. "
                "일반 비서처럼 '무엇이든 도와드려요'라고 하지 마세요.",
                message, SmalltalkOut, "answer_text", sink,
            ).value.answer_text
        else:
            answer = ("저는 채용공고 추천 서비스 잡다예요. "
                      "지역·직무·경력·기술로 공고 추천과 서비스 안내를 도와드려요.")
        if not streamed[0] and on_text is not None:
            on_text(answer)
        if notice:
            answer = notice + "\n\n" + answer
        times["total"] = int((time.monotonic() - started) * 1000)
        log = ChatLog(
            session_id=session_id,
            user_message=message,
            route=decision.route,
            route_confidence=decision.confidence,
            router_name=decision.router_name,
            router_meta={**(decision.router_meta or {}), "question_actor": actor},
            slots=slots.model_dump(),
            retrieved_job_ids=retrieved,
            answer_job_ids=[c.job.id for c in cards],
            answer=f"{answer}\n\n{follow_up}" if follow_up else answer,
            latency_ms=times,
            cost_usd=self.llm.cost + decision.cost_usd,
        )
        self.db.add(log)
        self.db.flush()
        return ChatResult(answer, decision.route, slots, cards, log.id, follow_up)
