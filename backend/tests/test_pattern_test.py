from pathlib import Path

import pytest
from sqlalchemy import func, select
from test_crawler import frame_setup, setup_crawl
from typer.testing import CliRunner

from jobda.crawl.crawler import load_seed_sites
from jobda.crawl.rules import CrawlPolicy
from jobda.db.models import CrawlPattern, ParsedPosting, PipelineRun, RawPosting
from jobda.pipeline.cli import app


@pytest.fixture
def crawl_fixture(db, tmp_path):
    return setup_crawl.__wrapped__(db, tmp_path)


def test_full_first_page_fields_and_no_database_writes(db, crawl_fixture):
    from jobda.crawl.pattern_test import test_site_patterns as check
    frame_setup(db, crawl_fixture)
    site, _, driver, config, cache, urls = crawl_fixture
    driver.pages[urls[1]] = '<div class="company">회사</div><iframe src="/frame/2"></iframe>'
    tables = (RawPosting, ParsedPosting, PipelineRun)
    before = [db.scalar(select(func.count()).select_from(t)) for t in tables]
    result = check(db, site, driver, CrawlPolicy(config, None), cache)
    assert result.summary()["total"] == 3
    assert len(result.rows) == 3
    assert result.summary()["fields"]["company"]["success"] == 3
    assert result.summary()["fields"]["title"]["success"] == 2
    assert result.summary()["fields"]["body"]["success"] == 3
    assert before == [db.scalar(select(func.count()).select_from(t)) for t in tables]
    detail = db.scalar(select(CrawlPattern).where(CrawlPattern.site_id == site.id,
                                                 CrawlPattern.page_type == "detail"))
    assert detail.last_test is None


def test_budget_reports_untested_rows_as_failures(db, crawl_fixture):
    from dataclasses import replace

    from jobda.crawl.pattern_test import test_site_patterns as check
    site, _, driver, config, cache, _ = crawl_fixture
    result = check(db, site, driver, CrawlPolicy(replace(config, max_requests_per_run=2), None), cache)
    summary = result.summary()
    assert summary["total"] == 3
    assert summary["tested"] == 1
    assert summary["budget_exhausted"] is True
    assert summary["fields"]["company"]["success"] == 1
    assert len(result.rows) == 3


def test_challenge_stops_remaining_details(db, crawl_fixture):
    from jobda.crawl.pattern_test import test_site_patterns as check
    site, _, driver, config, cache, urls = crawl_fixture
    driver.pages[urls[0]] = "<html>captcha</html>"
    result = check(db, site, driver, CrawlPolicy(config, None), cache)
    assert result.blocked == "captcha"
    assert result.tested == 0
    assert len(result.rows) == 3
    assert urls[1] not in driver.opened
    assert result.summary()["fields"]["company"]["rate"] == 0


def test_cli_only_save_persists_summary(db, tmp_path, monkeypatch):
    from contextlib import contextmanager

    from jobda.config import Settings
    from jobda.pipeline import cli
    sites = load_seed_sites(db, Path("seeds/fixtures.json"))
    (tmp_path / ".fixture-mode").touch()
    @contextmanager
    def session():
        yield db
    monkeypatch.setattr(cli, "SessionLocal", session)
    monkeypatch.setattr(cli, "get_settings", lambda: Settings(data_dir=tmp_path))
    # Avoid actual delays in this fixture-only integration test.
    for site in sites:
        site.request_delay_sec = 0
    db.flush()
    detail = db.scalar(select(CrawlPattern).where(CrawlPattern.site_id == sites[0].id,
                                                 CrawlPattern.page_type == "detail"))
    first = CliRunner().invoke(app, ["pattern-test", "--site", "saramin"])
    assert first.exit_code == 0, first.output
    assert "company" in first.output and "3건 중" in first.output
    assert detail.last_test is None
    saved = CliRunner().invoke(app, ["pattern-test", "--site", "saramin", "--save"])
    assert saved.exit_code == 0, saved.output
    assert detail.last_test["total"] == 3
    assert db.scalar(select(func.count()).select_from(RawPosting)) == 0


def test_cache_only_uses_expired_pages_and_never_opens_browser(db, crawl_fixture):
    from jobda.crawl.pattern_test import test_site_patterns as check
    site, _, driver, config, cache, _ = crawl_fixture
    for url, html in driver.pages.items():
        cache.put(url, html)
    cache.now = lambda: 10**12
    driver.open = lambda *a: pytest.fail("cache-only must not request pages")
    result = check(db, site, driver, CrawlPolicy(config, None), cache, cache_only=True)
    assert result.tested == 3
    cache._path(site.list_url, ".html").unlink()
    result = check(db, site, driver, CrawlPolicy(config, None), cache, cache_only=True)
    assert result.error == "FileNotFoundError"
