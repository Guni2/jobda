import logging
from collections import Counter, defaultdict
from datetime import date as Date
from datetime import datetime, time, timedelta
from threading import Lock, Thread
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

import jobda.pipeline.steps  # noqa: F401
from jobda.api.deps import get_db, require_admin
from jobda.api.schemas import (
    DailyCount,
    Failure,
    Feedback,
    JobClick,
    JobCount,
    Kpis,
    Overview,
    PatternIn,
    PatternView,
    Reactions,
    RouterStats,
    RunView,
    SiteIn,
    SiteView,
    StepView,
)
from jobda.config import get_settings
from jobda.db.models import ChatLog, CrawlPattern, Event, Job, PipelineRun, PipelineStepRun, RawPosting, Site
from jobda.db.session import SessionLocal
from jobda.pipeline.runner import build_deps, run_pipeline

router = APIRouter(prefix="/api/admin", dependencies=[Depends(require_admin)])
DB = Annotated[Session, Depends(get_db)]
# Duplicates are skipped at crawl time by detail URL (user decision 2026-11-07), so no dedup step.
STEPS = ("crawl", "parse", "refine", "index")
pipeline_lock = Lock()
KST = ZoneInfo("Asia/Seoul")
logger = logging.getLogger(__name__)


def day_start(day: Date) -> datetime:
    return datetime.combine(day, time(), KST)


def step_views(rows: list[PipelineStepRun]) -> list[StepView]:
    views = []
    for name in STEPS:
        matching = [r for r in rows if r.step == name]
        view = StepView(step=name)
        if matching:
            for field in ("in_count", "out_count", "failed_count", "skipped_count", "duration_ms"):
                setattr(view, field, sum(getattr(r, field) for r in matching))
            costs = [r.cost_usd for r in matching if r.cost_usd is not None]
            view.cost_usd = sum(costs) if costs else None
            view.status = (
                "partial" if view.failed_count or any(
                    "error" in r.meta or r.meta.get("status") == "partial"
                    or (any(r.meta["budget_exhausted"].values())
                        if isinstance(r.meta.get("budget_exhausted"), dict)
                        else r.meta.get("budget_exhausted", False))
                    for r in matching
                ) else "done"
            )
            for row in matching:
                metadata = dict(row.meta)
                legacy_budget = metadata.get("budget_exhausted")
                if isinstance(legacy_budget, dict):
                    metadata["budget_exhausted"] = any(legacy_budget.values())
                    metadata["budget_exhausted_by_site"] = legacy_budget
                for key, value in metadata.items():
                    if isinstance(value, bool):
                        view.meta[key] = view.meta.get(key, False) or value
                    elif isinstance(value, (int, float)):
                        view.meta[key] = view.meta.get(key, 0) + value
                    elif isinstance(value, dict):
                        if key == "body_status":
                            counts = view.meta.setdefault(key, {})
                            for status, count in value.items():
                                counts[status] = counts.get(status, 0) + count
                        elif key == "budget_exhausted_by_site":
                            by_site = view.meta.setdefault(key, {})
                            for site, exhausted in value.items():
                                by_site[site] = by_site.get(site, False) or exhausted
                        else:
                            view.meta.setdefault(key, {}).update(value)
                    else:
                        view.meta[key] = value
            view.meta["status"] = "partial" if view.status == "partial" else "success"
        views.append(view)
    return views


_RANK = {"fetched": 0, "parsed": 1, "duplicate": 1, "refined": 2, "indexed": 3}
_FAILED_AT = {"parse": 0, "refine": 1, "index": 2}


def postings_funnel(db: Session, start: datetime, end: datetime) -> dict[str, tuple[int, int, int]]:
    """(in, out, failed) per step for postings first collected in [start, end).

    Each posting is counted once at the furthest step it reached, so re-processing older postings
    never inflates the day: collected N -> parsed <= N -> refined -> stored.
    """
    rows = db.execute(
        select(RawPosting.status, RawPosting.error).where(
            RawPosting.fetched_at >= start, RawPosting.fetched_at < end, RawPosting.crawl_status == "ok"
        )
    ).all()
    reached = [0, 0, 0, 0]  # collected, parsed, refined, indexed
    failed = [0, 0, 0]  # at parse, refine, index
    for status, error in rows:
        if status == "failed":
            at = _FAILED_AT.get((error or "").split(":")[0], 0)
            failed[at] += 1
            rank = at
        else:
            rank = _RANK.get(status, 0)
        for i in range(rank + 1):
            reached[i] += 1
    return {
        "crawl": (reached[0], reached[0], 0),
        "parse": (reached[0], reached[1], failed[0]),
        "refine": (reached[1], reached[2], failed[1]),
        "index": (reached[2], reached[3], failed[2]),
    }


def apply_funnel(views: list[StepView], funnel: dict[str, tuple[int, int, int]]) -> list[StepView]:
    for view in views:
        n_in, n_out, n_failed = funnel[view.step]
        if view.step == "crawl":
            # New postings attempted today; duplicates stay as a separate count in meta.
            view.out_count = n_out
            view.in_count = n_out + view.failed_count + view.skipped_count
            view.meta["funnel"] = True
            if n_out:
                # A run that hit the request budget and was resumed is not a failure by itself.
                blocked = bool(view.meta.get("blocked"))
                view.status = "partial" if view.failed_count or blocked else "done"
                view.meta["status"] = "partial" if view.failed_count or blocked else "success"
            continue
        view.in_count, view.out_count, view.failed_count = n_in, n_out, n_failed
        if n_in and view.status == "waiting":
            view.status = "done"
        if n_failed:
            view.status = "partial"
        view.meta["status"] = "partial" if view.status == "partial" else "success"
    return views


@router.get("/overview", response_model=Overview)
def overview(db: DB, date: Date | None = None) -> Overview:
    day = date or datetime.now(KST).date()
    start, end = day_start(day), day_start(day + timedelta(days=1))
    runs = list(
        db.scalars(
            select(PipelineRun)
            .where(PipelineRun.started_at >= start, PipelineRun.started_at < end)
            .order_by(PipelineRun.id.desc())
        )
    )
    ids = [r.id for r in runs]
    rows = list(db.scalars(select(PipelineStepRun).where(PipelineStepRun.run_id.in_(ids))))
    steps = apply_funnel(step_views(rows), postings_funnel(db, start, end))
    counts = {s.step: s.out_count for s in steps}
    kpis = Kpis(
        collected=counts["crawl"],
        refined=counts["refine"],
        stored=counts["index"],
        failed=sum(s.failed_count for s in steps),
        searchable=db.scalar(
            select(func.count())
            .select_from(Job)
            .where(or_(Job.deadline.is_(None), Job.deadline >= datetime.now(KST).date()))
        )
        or 0,
        total_jobs=db.scalar(select(func.count()).select_from(Job)) or 0,
    )
    by_site: Counter[str] = Counter()
    for row in rows:
        if row.step == "crawl":
            by_site.update(row.meta.get("by_site", {}))
    daily_counts: Counter[Date] = Counter()
    history = db.execute(
        select(PipelineRun.started_at, PipelineStepRun.out_count)
        .join(PipelineStepRun, PipelineStepRun.run_id == PipelineRun.id)
        .where(
            PipelineRun.started_at >= day_start(day - timedelta(days=6)),
            PipelineRun.started_at < end,
            PipelineStepRun.step == "index",
        )
    )
    for timestamp, count in history:
        daily_counts[timestamp.astimezone(KST).date()] += count
    daily = [
        DailyCount(date=d, stored=daily_counts[d]) for i in range(6, -1, -1) if (d := day - timedelta(days=i))
    ]
    return Overview(
        date=day,
        kpis=kpis,
        by_site=dict(by_site),
        disabled_sites={s.name: s.disabled_reason for s in db.scalars(
            select(Site).where(Site.enabled.is_(False)))},
        steps=steps,
        daily=daily,
        last_run=RunView.model_validate(runs[0]) if runs else None,
    )


@router.get("/runs", response_model=list[RunView])
def runs(db: DB, limit: Annotated[int, Query(ge=1, le=100)] = 20) -> list[PipelineRun]:
    return list(db.scalars(select(PipelineRun).order_by(PipelineRun.id.desc()).limit(limit)))


@router.get("/runs/{run_id}")
def run_detail(run_id: int, db: DB) -> dict[str, object]:
    run = db.get(PipelineRun, run_id)
    if run is None:
        raise HTTPException(404, "실행 기록이 없습니다.")
    rows = list(db.scalars(select(PipelineStepRun).where(PipelineStepRun.run_id == run_id)))
    return {"run": RunView.model_validate(run), "steps": step_views(rows)}


def failure_step(raw: RawPosting) -> str:
    prefix = (raw.error or "").split(":")[0]
    return prefix if prefix in STEPS else "parse"


@router.get("/failures", response_model=list[Failure])
def failures(db: DB, step: str | None = None, date: Date | None = None) -> list[Failure]:
    day = date or datetime.now(KST).date()
    stmt = (
        select(RawPosting, Site.name)
        .join(Site, Site.id == RawPosting.site_id)
        .where(
            RawPosting.status == "failed",
            RawPosting.fetched_at >= day_start(day),
            RawPosting.fetched_at < day_start(day + timedelta(days=1)),
        )
    )
    return [
        Failure(raw_id=r.id, site=name, source_id=r.source_id, step=failure_step(r), error=r.error or "")
        for r, name in db.execute(stmt)
        if step is None or failure_step(r) == step
    ]


@router.post("/failures/{raw_id}/retry")
def retry(raw_id: int, db: DB) -> dict[str, str]:
    raw = db.get(RawPosting, raw_id)
    if raw is None:
        raise HTTPException(404, "원본이 없습니다.")
    if raw.status != "failed":
        raise HTTPException(409, "실패 건만 재시도할 수 있습니다.")
    if raw.crawl_status != "ok":
        raise HTTPException(409, "robots 또는 수집 오류는 사이트 설정 확인 후 다시 수집하세요.")
    step = failure_step(raw)
    raw.status = {"parse": "fetched", "refine": "parsed", "index": "refined"}.get(
        step, "fetched"
    )
    raw.error = None
    db.flush()
    return {"status": raw.status}


def run_background() -> None:
    try:
        with SessionLocal() as db:
            run_pipeline(db, list(STEPS), build_deps(get_settings()))
    except Exception as exc:
        logger.error("Pipeline background failure kind=%s", type(exc).__name__)
    finally:
        pipeline_lock.release()


@router.post("/pipeline/run", status_code=202)
def run_now(db: DB) -> dict[str, str]:
    if not pipeline_lock.acquire(blocking=False):
        raise HTTPException(409, "이미 실행 중입니다.")
    try:
        if db.scalar(select(PipelineRun.id).where(PipelineRun.status == "running").limit(1)) is not None:
            raise HTTPException(409, "이미 실행 중입니다.")
        Thread(target=run_background, daemon=True).start()
    except Exception:
        pipeline_lock.release()
        raise
    return {"status": "started"}


@router.get("/reactions", response_model=Reactions)
def reactions(db: DB, days: Annotated[int, Query(ge=1, le=30)] = 7) -> Reactions:
    start = datetime.now(KST) - timedelta(days=days)
    counts: dict[int, Counter[str]] = defaultdict(Counter)
    for event in db.scalars(select(Event).where(Event.created_at >= start)):
        counts[event.job_id][event.type] += 1
    recommended, clicked = [], []
    up = down = 0
    for job_id, c in counts.items():
        job = db.get(Job, job_id)
        if job is None:
            continue
        if c["impression"]:
            recommended.append(
                JobCount(id=job.id, company=job.company, title=job.title, count=c["impression"])
            )
        if c["click_source"]:
            clicked.append(
                JobClick(
                    id=job.id,
                    company=job.company,
                    title=job.title,
                    count=c["click_source"],
                    ctr=c["click_source"] / c["impression"] if c["impression"] else 0,
                )
            )
        up, down = up + c["feedback_up"], down + c["feedback_down"]
    routes = dict(
        db.execute(
            select(ChatLog.route, func.count()).where(ChatLog.created_at >= start).group_by(ChatLog.route)
        ).all()
    )
    router_times: dict[str, list[int]] = defaultdict(list)
    fallback_reasons: Counter[str] = Counter()
    for log in db.scalars(select(ChatLog).where(ChatLog.created_at >= start)):
        router_times[log.router_name].append(log.latency_ms.get("route", 0))
        if log.router_name == "jev→llm":
            reason = (log.router_meta or {}).get("fallback_reason")
            fallback_reasons[reason if reason in (
                "low_confidence", "error", "timeout", "invalid_response"
            ) else "unknown"] += 1
    attempted = len(router_times.get("jev", [])) + len(router_times.get("jev→llm", []))
    return Reactions(
        top_recommended=sorted(recommended, key=lambda j: (-j.count, j.id))[:10],
        top_clicked=sorted(clicked, key=lambda j: (-j.count, j.id))[:10],
        feedback=Feedback(up=up, down=down),
        routes=routes,
        routers=[RouterStats(router_name=name, count=len(times), avg_latency_ms=sum(times)/len(times))
                 for name, times in sorted(router_times.items())],
        router_fallback_rate=len(router_times.get("jev→llm", []))/attempted if attempted else 0,
        router_fallback_reasons=dict(fallback_reasons),
    )


@router.get("/sites", response_model=list[SiteView])
def sites(db: DB) -> list[Site]:
    return list(db.scalars(select(Site).order_by(Site.id)))


@router.post("/sites", response_model=SiteView)
def create_site(req: SiteIn, db: DB) -> Site:
    if db.scalar(select(Site.id).where(Site.base_domain == req.base_domain)):
        raise HTTPException(409, "이미 등록한 도메인입니다.")
    site = Site(**req.model_dump())
    db.add(site)
    db.flush()
    return site


@router.put("/sites/{site_id}", response_model=SiteView)
def update_site(site_id: int, req: SiteIn, db: DB) -> Site:
    site = db.get(Site, site_id)
    if site is None:
        raise HTTPException(404, "사이트가 없습니다.")
    if db.scalar(select(Site.id).where(Site.base_domain == req.base_domain, Site.id != site_id)):
        raise HTTPException(409, "이미 등록한 도메인입니다.")
    for key, value in req.model_dump().items():
        setattr(site, key, value)
    db.flush()
    return site


@router.get("/sites/{site_id}/patterns", response_model=list[PatternView])
def patterns(site_id: int, db: DB) -> list[CrawlPattern]:
    return list(
        db.scalars(
            select(CrawlPattern)
            .where(CrawlPattern.site_id == site_id, CrawlPattern.is_active.is_(True))
            .order_by(CrawlPattern.page_type)
        )
    )


@router.put("/sites/{site_id}/patterns/{page_type}", response_model=PatternView)
def save_pattern(site_id: int, page_type: str, req: PatternIn, db: DB) -> CrawlPattern:
    if page_type not in ("list", "detail"):
        raise HTTPException(422, "page_type must be list or detail")
    if db.scalar(select(Site).where(Site.id == site_id).with_for_update()) is None:
        raise HTTPException(404, "사이트가 없습니다.")
    versions = list(
        db.scalars(
            select(CrawlPattern).where(CrawlPattern.site_id == site_id, CrawlPattern.page_type == page_type)
        )
    )
    version = max((p.version for p in versions), default=0) + 1
    for pattern in versions:
        pattern.is_active = False
    db.flush()
    pattern = CrawlPattern(
        site_id=site_id,
        page_type=page_type,
        version=version,
        fields=req.fields,
        sample_url=req.sample_url,
        is_active=True,
    )
    db.add(pattern)
    db.flush()
    return pattern
