import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal
from urllib.parse import parse_qsl, urlsplit

from sqlalchemy.orm import Session

from jobda.config import Settings
from jobda.crawl.browser import BrowserDriver, SeleniumDriver
from jobda.crawl.saramin_api import JobSearchClient, SaraminApiClient
from jobda.db.models import PipelineRun, PipelineStepRun, Site
from jobda.index.embedder import make_embedder
from jobda.llm.openai_client import make_llm
from jobda.parse.ocr.base import OCREngine
from jobda.parse.ocr.easyocr import EasyOCREngine
from jobda.parse.ocr.fake import FakeOCR
from jobda.parse.ocr.paddle import PaddleOCREngine
from jobda.pipeline.fixtures import fixture_driver


@dataclass
class StepResult:
    in_count: int
    out_count: int
    failed_count: int = 0
    skipped_count: int = 0
    cost_usd: float | None = None
    meta: dict[str, Any] = field(default_factory=dict)
    status: Literal["success", "partial"] = "success"


@dataclass
class Deps:
    settings: Settings
    driver_factory: Callable[[], BrowserDriver]
    ocr: OCREngine
    llm: Any
    embedder: Any
    saramin_client_factory: Callable[[Site], JobSearchClient] | None = None

    def __post_init__(self) -> None:
        if self.saramin_client_factory is None:
            self.saramin_client_factory = lambda site: SaraminApiClient(
                self.settings.saramin_api_key, self.settings.saramin_api_base,
                request_delay_sec=site.request_delay_sec,
                search_params=dict(parse_qsl(urlsplit(site.list_url).query)),
            )


def build_deps(settings: Settings) -> Deps:
    return Deps(
        settings,
        fixture_driver if (settings.data_dir / ".fixture-mode").exists() else SeleniumDriver,
        (FakeOCR() if settings.ocr_engine == "fake" else
         EasyOCREngine() if settings.ocr_engine == "easyocr" else PaddleOCREngine()),
        make_llm(settings),
        make_embedder(settings),
    )


StepFn = Callable[[Session, PipelineRun, Deps], StepResult]
STEP_REGISTRY: dict[str, StepFn] = {}


def run_pipeline(
    db: Session, steps: list[str], deps: Deps, trigger: Literal["manual", "schedule"] = "manual"
) -> PipelineRun:
    run = PipelineRun(trigger=trigger, status="running")
    db.add(run)
    db.commit()
    partial = False
    for name in steps:
        started = time.monotonic()
        step = PipelineStepRun(run_id=run.id, step=name)
        try:
            result = STEP_REGISTRY[name](db, run, deps)
            step.in_count = result.in_count
            step.out_count = result.out_count
            step.failed_count = result.failed_count
            step.skipped_count = result.skipped_count
            step.cost_usd = result.cost_usd
            status = "partial" if result.failed_count or result.status == "partial" else "success"
            step.meta = result.meta | {"status": status}
            partial = partial or status == "partial"
        except Exception as exc:
            db.rollback()
            step.meta = {"error": type(exc).__name__}
            run.status = "failed"
        step.duration_ms = int((time.monotonic() - started) * 1000)
        db.add(step)
        db.commit()
        if run.status == "failed":
            break
    if run.status != "failed":
        run.status = "partial" if partial else "success"
    run.finished_at = datetime.now(UTC)
    db.commit()
    return run
