from sqlalchemy import select

from jobda.config import Settings
from jobda.crawl.browser import FakeDriver
from jobda.db.models import PipelineStepRun
from jobda.pipeline.runner import STEP_REGISTRY, Deps, StepResult, run_pipeline


def deps():
    return Deps(Settings(database_url="postgresql+psycopg://x/y"), lambda: FakeDriver({}), None, None, None)


def test_partial_run(db, monkeypatch):
    monkeypatch.setitem(STEP_REGISTRY, "first", lambda db, run, deps: StepResult(3, 3))
    monkeypatch.setitem(STEP_REGISTRY, "second", lambda db, run, deps: StepResult(3, 2, failed_count=1))
    run = run_pipeline(db, ["first", "second"], deps())
    steps = db.scalars(select(PipelineStepRun).where(PipelineStepRun.run_id == run.id)).all()
    assert run.status == "partial"
    assert len(steps) == 2
    assert all(step.duration_ms >= 0 for step in steps)


def test_exception_stops_run(db, monkeypatch):
    called = []

    def fail(db, run, deps):
        raise RuntimeError("broken")

    monkeypatch.setitem(STEP_REGISTRY, "first", fail)
    monkeypatch.setitem(STEP_REGISTRY, "second", lambda db, run, deps: called.append(True))
    run = run_pipeline(db, ["first", "second"], deps())
    step = db.scalar(select(PipelineStepRun).where(PipelineStepRun.run_id == run.id))
    assert run.status == "failed"
    assert step.meta["error"]
    assert step.failed_count == 0
    assert not called


def test_run_cli_steps_option(monkeypatch):
    from typer.testing import CliRunner

    from jobda.pipeline import cli
    called = []
    monkeypatch.setattr(cli, "execute", lambda steps, site: called.append((steps, site)))
    result = CliRunner().invoke(cli.app, ["run", "--steps", "parse,dedup"])
    assert result.exit_code == 0, result.output
    assert called == [(["parse", "dedup"], "all")]


def test_crawl_all_skips_disabled_sites(db):
    from jobda.db.models import PipelineRun, Site
    from jobda.pipeline.steps import crawl_step

    db.add(Site(name="사람인", base_domain="www.saramin.co.kr",
                list_url="https://www.saramin.co.kr/list", enabled=False))
    run = PipelineRun()
    db.add(run)
    db.flush()
    adapters = deps()
    adapters.driver_factory = lambda: (_ for _ in ()).throw(AssertionError("must not open browser"))
    result = crawl_step(db, run, adapters)
    assert (result.in_count, result.out_count, result.failed_count) == (0, 0, 0)
