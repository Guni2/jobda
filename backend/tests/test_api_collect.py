from copy import deepcopy
from pathlib import Path

from sqlalchemy import select
from test_parse_saramin import job

from jobda.config import Settings
from jobda.db.models import ParsedPosting, PipelineRun, RawPosting, Site
from jobda.pipeline.runner import Deps


def setup(db):
    site = Site(
        name="사람인",
        base_domain="www.saramin.co.kr",
        list_url="https://oapi.saramin.co.kr/job-search",
        fetch_mode="api",
        request_delay_sec=0,
    )
    run = PipelineRun()
    db.add_all([site, run])
    db.flush()
    return site, run


def test_collect_and_duplicate_retry(db):
    from jobda.crawl.api_collect import api_collect
    from jobda.crawl.saramin_api import FakeSaraminClient

    site, run = setup(db)
    inactive = deepcopy(job())
    inactive.update(id="2", active=0)
    client = FakeSaraminClient([[job(), inactive]])
    first = api_collect(db, site, client, run.id, 1)
    assert (first.listed, first.fetched, first.duplicates) == (2, 1, 0)
    raw = db.scalar(select(RawPosting))
    assert raw.api_payload == job()
    assert raw.html_path is None and raw.crawl_status == "ok"
    assert len(raw.raw_hash) == 64 and raw.run_id == run.id
    second = api_collect(db, site, client, run.id, 1)
    assert (second.fetched, second.duplicates) == (0, 1)
    raw.status = "failed"
    raw.error = "old error"
    third = api_collect(db, site, client, run.id, 1)
    assert third.fetched == 1 and raw.status == "fetched" and raw.error is None
    assert len(db.scalars(select(RawPosting)).all()) == 1


def test_quota_keeps_previous_page(db):
    from jobda.crawl.api_collect import api_collect
    from jobda.crawl.saramin_api import ApiQuotaExceeded

    site, run = setup(db)

    class Quota:
        def fetch_page(self, start, count):
            assert count == 100
            if start:
                raise ApiQuotaExceeded()
            return [job()]

    result = api_collect(db, site, Quota(), run.id, 3)
    assert (result.listed, result.fetched, result.blocked) == (1, 1, "api_quota")


def test_missing_key_continues_other_site_without_api_browser(db, tmp_path, monkeypatch):
    from jobda.crawl.crawler import CrawlResult
    from jobda.pipeline import steps

    site, run = setup(db)
    other = Site(
        name="잡코리아", base_domain="www.jobkorea.co.kr", list_url="https://www.jobkorea.co.kr/list"
    )
    db.add(other)
    db.flush()
    visited = []
    monkeypatch.setattr(
        steps,
        "crawl_site",
        lambda db, site, *args, **kw: visited.append(site.name) or CrawlResult(listed=1, fetched=1),
    )

    class Driver:
        def close(self):
            pass

    deps = Deps(
        Settings(database_url="postgresql+psycopg://unused/test", data_dir=tmp_path), Driver, None, None, None
    )
    result = steps.crawl_step(db, run, deps)
    assert visited == ["잡코리아"]
    assert result.meta["site_errors"] == {"사람인": "ApiKeyMissing"}
    assert result.out_count == 1 and result.failed_count == 1
    assert site.robots_checked_at is None


def test_api_parse_without_patterns_or_ocr(db, tmp_path):
    from jobda.crawl.api_collect import api_collect
    from jobda.crawl.saramin_api import FakeSaraminClient
    from jobda.parse.step import parse_step

    site, run = setup(db)
    api_collect(db, site, FakeSaraminClient([[job()]]), run.id, 1)

    class NoOCR:
        def extract(self, image):
            raise AssertionError("API payload must not invoke OCR")

    deps = Deps(
        Settings(database_url="postgresql+psycopg://unused/test", data_dir=tmp_path),
        None,
        NoOCR(),
        None,
        None,
    )
    result = parse_step(db, run, deps)
    parsed = db.scalar(select(ParsedPosting))
    assert (result.in_count, result.out_count, result.failed_count) == (1, 1, 0)
    assert parsed.meta["body_status"] == "api"
    assert result.meta["body_status"]["api"] == 1
    assert parsed.fields["title"] == "Python 개발자"
    assert parsed.text_from_ocr == ""


def test_real_seed_crawl_mode(db):
    from jobda.crawl.crawler import load_seed_sites

    sites = load_seed_sites(db, Path("seeds/sites.json"))
    site = next(s for s in sites if s.name == "사람인")
    assert site.fetch_mode == "crawl" and site.enabled and site.disabled_reason is None
    from jobda.api.schemas import SiteView

    assert SiteView.model_validate(site).fetch_mode == "crawl"


def test_site_can_be_listed_and_edited_readonly_mode(client, db):
    from jobda.crawl.crawler import load_seed_sites

    load_seed_sites(db, Path("seeds/sites.json"))
    headers = {"X-Admin-Token": "dev-admin"}
    response = client.get("/api/admin/sites", headers=headers)
    assert response.status_code == 200
    site = next(s for s in response.json() if s["name"] == "사람인")
    site["request_delay_sec"] = 4
    site["fetch_mode"] = "api"
    updated = client.put(f"/api/admin/sites/{site['id']}", headers=headers, json=site)
    assert updated.status_code == 200
    assert updated.json()["fetch_mode"] == "crawl"


def test_api_funnel_refine_index_and_quota_status(client, db, tmp_path):
    import json
    import shutil

    from test_refine import posting

    from jobda.crawl.saramin_api import ApiQuotaExceeded
    from jobda.db.models import Job
    from jobda.index.embedder import FakeEmbedder
    from jobda.llm.fake import FakeLLM
    from jobda.pipeline.runner import run_pipeline

    site, _ = setup(db)
    shutil.copytree(Path("../data/ref"), tmp_path / "ref")

    class Quota:
        def fetch_page(self, start, count):
            if start:
                raise ApiQuotaExceeded()
            return [job()]

    prompts = []

    def refine(system, user, schema):
        fields = json.loads(user)["fields"]
        prompts.append(fields["body"])
        assert "Python,SQL" in fields["body"]
        return posting(company=fields["company"], title=fields["title"], required_skills=["Python", "SQL"])

    deps = Deps(
        Settings(database_url="postgresql+psycopg://unused/test", data_dir=tmp_path),
        None,
        None,
        FakeLLM(refine),
        FakeEmbedder(),
        lambda site: Quota(),
    )
    from jobda.pipeline import steps
    from jobda.pipeline.runner import STEP_REGISTRY

    previous = STEP_REGISTRY["crawl"]
    STEP_REGISTRY["crawl"] = lambda db, run, deps: steps.crawl_step(db, run, deps, max_pages=3)
    try:
        run = run_pipeline(db, ["crawl", "parse", "refine", "index"], deps)
    finally:
        STEP_REGISTRY["crawl"] = previous
    assert run.status == "partial"
    stored = db.scalar(select(Job))
    assert stored.body_status == "api"
    assert stored.required_skills == ["Python", "SQL"]
    assert prompts
    response = client.get("/api/admin/overview", headers={"X-Admin-Token": "dev-admin"})
    assert response.status_code == 200
    overview = response.json()
    assert overview["kpis"]["collected"] == overview["kpis"]["refined"] == overview["kpis"]["stored"] == 1
    views = {s["step"]: s for s in overview["steps"]}
    assert all(s["out_count"] == 1 for s in views.values())
    assert views["parse"]["meta"]["body_status"]["api"] == 1
    assert views["crawl"]["meta"]["blocked"] == {"사람인": "api_quota"}
    assert views["crawl"]["status"] == "partial"
    assert client.get("/api/jobs/" + str(stored.id)).status_code == 200


def test_later_api_failure_preserves_collection_counters(db, tmp_path):
    from jobda.crawl.saramin_api import SaraminApiError
    from jobda.pipeline.steps import crawl_step

    site, run = setup(db)

    class FailsSecondPage:
        def fetch_page(self, start, count):
            if start:
                raise SaraminApiError("sanitized failure")
            return [job(), job()]

    deps = Deps(
        Settings(database_url="postgresql+psycopg://unused/test", data_dir=tmp_path),
        None,
        None,
        None,
        None,
        lambda site: FailsSecondPage(),
    )
    result = crawl_step(db, run, deps, max_pages=3)
    assert (result.in_count, result.out_count, result.failed_count) == (2, 1, 1)
    assert result.meta["listed"] == 2
    assert result.meta["duplicates"] == 1
    assert result.meta["by_site"] == {"사람인": 1}
    assert result.meta["site_errors"] == {"사람인": "SaraminApiError"}
    assert len(db.scalars(select(RawPosting)).all()) == 1
