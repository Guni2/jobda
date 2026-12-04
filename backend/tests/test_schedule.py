"""Daily collection: --max-pages plumbing and the scheduler loop."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from typer.testing import CliRunner

from jobda.pipeline import cli
from jobda.pipeline.schedule import next_run_at, run_daily

KST = ZoneInfo("Asia/Seoul")


def test_next_run_is_today_before_the_hour_and_tomorrow_after():
    assert next_run_at(datetime(2026, 11, 7, 5, 59, tzinfo=KST), "06:00") == datetime(
        2026, 11, 7, 6, 0, tzinfo=KST
    )
    assert next_run_at(datetime(2026, 11, 7, 6, 0, tzinfo=KST), "06:00") == datetime(
        2026, 11, 8, 6, 0, tzinfo=KST
    )
    assert next_run_at(datetime(2026, 11, 7, 23, 0, tzinfo=KST), "06:30") == datetime(
        2026, 11, 8, 6, 30, tzinfo=KST
    )


def test_bad_time_is_rejected():
    with pytest.raises(ValueError):
        next_run_at(datetime(2026, 11, 7, tzinfo=KST), "25:00")


def test_six_daily_runs_and_rollover():
    clock = [datetime(2026, 11, 25, 5, 59, tzinfo=KST)]
    runs = []

    def sleep(seconds):
        clock[0] = datetime.fromtimestamp(clock[0].timestamp() + seconds, KST)

    run_daily(lambda: runs.append(clock[0]), "08:00,10:00,12:00,14:00,16:00,18:00",
              now=lambda: clock[0], sleep=sleep, iterations=7)
    assert [(run.day, run.hour) for run in runs] == [
        (25, 8), (25, 10), (25, 12), (25, 14), (25, 16), (25, 18), (26, 8)
    ]


def test_run_daily_sleeps_until_each_run_and_survives_a_failed_run():
    clock = [datetime(2026, 11, 7, 5, 0, tzinfo=KST)]
    slept: list[float] = []
    runs: list[datetime] = []

    def sleep(seconds: float) -> None:
        slept.append(seconds)
        clock[0] = clock[0].fromtimestamp(clock[0].timestamp() + seconds, KST)

    def job() -> None:
        runs.append(clock[0])
        if len(runs) == 1:
            raise RuntimeError("site down")

    run_daily(job, "06:00", now=lambda: clock[0], sleep=sleep, iterations=2)
    assert runs == [datetime(2026, 11, 7, 6, 0, tzinfo=KST), datetime(2026, 11, 8, 6, 0, tzinfo=KST)]
    assert slept[0] == 3600


def test_crawl_cli_passes_max_pages(monkeypatch):
    seen = {}
    monkeypatch.setattr(
        cli,
        "execute",
        lambda steps, site, max_pages=1: seen.update(steps=steps, site=site, max_pages=max_pages),
    )
    result = CliRunner().invoke(cli.app, ["crawl", "--site", "jobkorea", "--max-pages", "3"])
    assert result.exit_code == 0, result.output
    assert seen == {"steps": ["crawl"], "site": "jobkorea", "max_pages": 3}


def test_crawl_cli_caps_max_pages(monkeypatch):
    monkeypatch.setattr(cli, "execute", lambda *a, **k: None)
    assert CliRunner().invoke(cli.app, ["crawl", "--max-pages", "6"]).exit_code != 0


def test_crawl_step_forwards_max_pages(db, monkeypatch, tmp_path):
    from types import SimpleNamespace

    from jobda.crawl.crawler import CrawlResult
    from jobda.db.models import PipelineRun, Site
    from jobda.pipeline import steps

    db.add(Site(name="잡코리아", base_domain="www.jobkorea.co.kr", list_url="https://www.jobkorea.co.kr/x"))
    run = PipelineRun()
    db.add(run)
    db.flush()
    got = {}

    def fake_crawl(db_, site, driver, policy, cache, run_id, max_pages=1, *, refresh_listing=False):
        assert refresh_listing
        got["max_pages"] = max_pages
        return CrawlResult()

    monkeypatch.setattr(steps, "crawl_site", fake_crawl)
    deps = SimpleNamespace(
        settings=SimpleNamespace(data_dir=tmp_path),
        driver_factory=lambda: SimpleNamespace(close=lambda: None),
    )
    steps.crawl_step(db, run, deps, site_name="잡코리아", max_pages=4)
    assert got["max_pages"] == 4
