import hmac
import json
import queue
import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from jobda.api.deps import get_chat_service, get_db
from jobda.api.schemas import ChatRequest, ChatResponse, EventIn, JobCard, PopularJob, SlotsView, card_view
from jobda.chat.service import ChatResult, ChatService, JobCardData
from jobda.config import get_settings
from jobda.db.models import ChatLog, Event, Job
from jobda.llm.base import LLMError, LLMRefusal

router = APIRouter(prefix="/api")
DB = Annotated[Session, Depends(get_db)]


def _budget_exempt(x_budget_exempt: Annotated[str, Header()] = "") -> bool:
    token = get_settings().admin_token
    return bool(token) and hmac.compare_digest(x_budget_exempt.encode(), token.encode())


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest, service: Annotated[ChatService, Depends(get_chat_service)],
         budget_exempt: Annotated[bool, Depends(_budget_exempt)],
         x_question_actor: Annotated[str | None, Header()] = None) -> ChatResponse:
    try:
        result = service.handle(
            req.session_id, req.message, [turn.model_dump() for turn in req.history], req.slots,
            seen_job_ids=req.seen_job_ids, actor=x_question_actor, budget_exempt=budget_exempt,
        )
    except (LLMError, LLMRefusal, ValueError):
        raise HTTPException(
            status_code=503, detail="답변을 준비하지 못했어요. 잠시 후 다시 시도해 주세요."
        ) from None
    return _response(result)


def _response(result: ChatResult) -> ChatResponse:
    return ChatResponse(
        answer=result.answer,
        follow_up=result.follow_up,
        route=result.route,
        slots=SlotsView(**result.slots.model_dump()),
        jobs=[card_view(c) for c in result.cards],
        chat_log_id=result.chat_log_id,
    )


def _sse(event: str, data: object) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/chat/stream")
def chat_stream(
    req: ChatRequest, service: Annotated[ChatService, Depends(get_chat_service)],
    budget_exempt: Annotated[bool, Depends(_budget_exempt)],
    x_question_actor: Annotated[str | None, Header()] = None,
) -> StreamingResponse:
    """Same as /chat, but answer text arrives as `delta` events and the cards in one `done` event."""
    events: queue.Queue[tuple[str, object] | None] = queue.Queue()

    def work() -> None:
        try:
            result = service.handle(
                req.session_id, req.message, [turn.model_dump() for turn in req.history], req.slots,
                on_text=lambda piece: events.put(("delta", {"text": piece})),
                seen_job_ids=req.seen_job_ids, actor=x_question_actor, budget_exempt=budget_exempt,
            )
            events.put(("done", _response(result).model_dump(mode="json")))
        except (LLMError, LLMRefusal, ValueError):
            events.put(("error", {"detail": "답변을 준비하지 못했어요. 잠시 후 다시 시도해 주세요."}))
        except Exception:
            events.put(("error", {"detail": "답변을 준비하지 못했어요. 잠시 후 다시 시도해 주세요."}))
            raise
        finally:
            events.put(None)

    def stream() -> Iterator[str]:
        worker = threading.Thread(target=work, daemon=True)
        worker.start()
        while (item := events.get()) is not None:
            yield _sse(*item)
        worker.join()

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/jobs/popular", response_model=list[PopularJob])
def popular(
    db: DB, days: Annotated[int, Query(ge=1, le=30)] = 7, limit: Annotated[int, Query(ge=1, le=20)] = 3
) -> list[PopularJob]:
    count = func.count(Event.id)
    rows = db.execute(
        select(Job, count)
        .join(Event, Event.job_id == Job.id)
        .where(Event.type == "impression", Event.created_at >= datetime.now(UTC) - timedelta(days=days))
        .group_by(Job.id)
        .order_by(count.desc(), Job.id)
        .limit(limit)
    )
    return [
        PopularJob(
            id=j.id,
            company=j.company,
            title=j.title,
            location=" ".join(filter(None, (j.location_sido, j.location_sigungu))),
            deadline=j.deadline,
            count=n,
        )
        for j, n in rows
    ]


@router.get("/jobs/{job_id}", response_model=JobCard)
def get_job(job_id: int, db: DB) -> JobCard:
    j = db.get(Job, job_id)
    if j is None:
        raise HTTPException(status_code=404, detail="공고를 찾지 못했어요.")
    return card_view(JobCardData(j, "", []))


@router.post("/events", status_code=204)
def event(req: EventIn, db: DB) -> Response:
    if db.get(Job, req.job_id) is None:
        raise HTTPException(status_code=404, detail="공고를 찾지 못했어요.")
    if req.chat_log_id is not None and db.get(ChatLog, req.chat_log_id) is None:
        raise HTTPException(status_code=404, detail="대화를 찾지 못했어요.")
    db.add(Event(**req.model_dump()))
    db.flush()
    return Response(status_code=204)


@router.get("/health")
def health(db: DB) -> dict[str, bool]:
    db.execute(text("SELECT 1"))
    return {"ok": True, "db": True}
