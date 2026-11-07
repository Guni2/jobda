import pytest
from sqlalchemy import select

from jobda.api import admin
from jobda.db.models import CrawlPattern, PipelineRun, PipelineStepRun, RawPosting, Site

HEADERS = {"X-Admin-Token": "dev-admin"}


def test_auth(client):
    assert client.get("/api/admin/overview").status_code == 401


def test_disabled_reason_roundtrip_and_overview(client):
    data = dict(
        name="사람인",
        base_domain="www.saramin.co.kr",
        list_url="https://www.saramin.co.kr/list",
        enabled=False,
        disabled_reason="헤드리스 접속 불가",
    )
    created = client.post("/api/admin/sites", headers=HEADERS, json=data).json()
    assert created["disabled_reason"] == data["disabled_reason"]
    overview = client.get("/api/admin/overview", headers=HEADERS).json()
    assert overview["disabled_sites"] == {"사람인": data["disabled_reason"]}
    assert overview["kpis"]["failed"] == 0
    data["disabled_reason"] = "검토 완료"
    updated = client.put(f"/api/admin/sites/{created['id']}", headers=HEADERS, json=data).json()
    assert updated["disabled_reason"] == "검토 완료"
    data["disabled_reason"] = None
    assert (
        client.put(f"/api/admin/sites/{created['id']}", headers=HEADERS, json=data).json()["disabled_reason"]
        is None
    )


def test_empty_overview(client):
    response = client.get("/api/admin/overview?date=2000-01-01", headers=HEADERS)
    assert response.status_code == 200
    body = response.json()
    assert set(s["step"] for s in body["steps"]) == {"crawl", "parse", "refine", "index"}
    assert all(s["status"] == "waiting" for s in body["steps"])
    assert all(v == 0 for v in body["kpis"].values())
    assert len(body["daily"]) == 7


def test_overview_funnel_follows_todays_postings_not_reprocessing(client, db):
    from datetime import UTC, datetime, timedelta

    site = Site(name="잡코리아", base_domain="www.jobkorea.co.kr", list_url="https://www.jobkorea.co.kr/x")
    db.add(site)
    db.flush()

    def raw(i, status, error=None, days_ago=0):
        r = RawPosting(
            site_id=site.id, source_id=str(i), url=f"u{i}", raw_hash="h", status=status, error=error
        )
        if days_ago:
            r.fetched_at = datetime.now(UTC) - timedelta(days=days_ago)
        return r

    db.add_all(
        [
            raw(1, "indexed"),
            raw(2, "indexed"),
            raw(3, "refined"),
            raw(4, "failed", "refine: LLMError"),
            raw(5, "failed", "parse: ValueError"),
            raw(6, "indexed", days_ago=2),
        ]
    )
    run = PipelineRun(status="success")
    db.add(run)
    db.flush()
    db.add_all(
        [
            PipelineStepRun(
                run_id=run.id,
                step="crawl",
                in_count=9,
                out_count=5,
                meta={"by_site": {"잡코리아": 5}, "duplicates": 4},
            ),
            # Re-processing old postings must not inflate the funnel.
            PipelineStepRun(run_id=run.id, step="index", in_count=40, out_count=40),
        ]
    )
    db.flush()
    body = client.get("/api/admin/overview", headers=HEADERS).json()
    steps = {s["step"]: s for s in body["steps"]}
    assert list(steps) == ["crawl", "parse", "refine", "index"]
    assert (steps["crawl"]["out_count"], steps["crawl"]["meta"]["duplicates"]) == (5, 4)
    # crawl input = new postings attempted today (collected + failed + skipped), not summed list sizes
    assert (steps["crawl"]["in_count"], steps["crawl"]["pass_rate"]) == (5, 1.0)
    assert (steps["parse"]["in_count"], steps["parse"]["out_count"], steps["parse"]["failed_count"]) == (
        5,
        4,
        1,
    )
    assert (steps["refine"]["in_count"], steps["refine"]["out_count"], steps["refine"]["failed_count"]) == (
        4,
        3,
        1,
    )
    assert (steps["index"]["in_count"], steps["index"]["out_count"]) == (3, 2)
    assert body["kpis"]["collected"] == 5
    assert body["kpis"]["refined"] == 3
    assert body["kpis"]["stored"] == 2
    assert body["kpis"]["failed"] == 2
    assert body["by_site"] == {"잡코리아": 5}
    assert client.get(f"/api/admin/runs/{run.id}", headers=HEADERS).status_code == 200


def test_retry(client, db):
    site = Site(name="s", base_domain="site", list_url="https://site/list")
    db.add(site)
    db.flush()
    raw = RawPosting(
        site_id=site.id, source_id="1", url="u", raw_hash="h", status="failed", error="refine: LLMError"
    )
    db.add(raw)
    db.flush()
    response = client.post(f"/api/admin/failures/{raw.id}/retry", headers=HEADERS)
    assert response.status_code == 200
    assert raw.status == "parsed"
    raw.status, raw.error = "failed", "missing: company"
    db.flush()
    client.post(f"/api/admin/failures/{raw.id}/retry", headers=HEADERS)
    assert raw.status == "fetched"


def test_run_conflict(client):
    assert admin.pipeline_lock.acquire(blocking=False)
    try:
        assert client.post("/api/admin/pipeline/run", headers=HEADERS).status_code == 409
    finally:
        admin.pipeline_lock.release()


def test_pattern_versions_and_sites(client, db):
    site_data = dict(
        name="s",
        base_domain="example.org",
        list_url="https://example.org/jobs",
        enabled=False,
        request_delay_sec=3,
        max_requests_per_run=100,
        cache_ttl_hours=24,
    )
    r = client.post("/api/admin/sites", headers=HEADERS, json=site_data)
    assert r.status_code == 200
    site_id = r.json()["id"]
    for version in (1, 2):
        r = client.put(
            f"/api/admin/sites/{site_id}/patterns/list",
            headers=HEADERS,
            json={"fields": {"job_link": "//a"}, "sample_url": "https://example.org/jobs"},
        )
        assert r.status_code == 200
        assert r.json()["version"] == version
    patterns = db.scalars(select(CrawlPattern).where(CrawlPattern.site_id == site_id)).all()
    assert sum(p.is_active for p in patterns) == 1
    assert not db.get(Site, site_id).enabled
    assert len(client.get("/api/admin/sites", headers=HEADERS).json()) == 1


def test_reactions_empty(client):
    body = client.get("/api/admin/reactions?days=7", headers=HEADERS).json()
    assert body["top_recommended"] == []
    assert body["feedback"]["up"] == 0
    assert body["routes"] == {}
    assert body["routers"] == []
    assert body["router_fallback_rate"] == 0


def test_router_stats_period_counts_and_latency(client, db):
    from datetime import UTC, datetime, timedelta

    from jobda.db.models import ChatLog

    for name, latency, days in [
        ("jev", 100, 0),
        ("jev→llm", 300, 0),
        ("jev→llm", 500, 0),
        ("llm", 200, 0),
        ("jev", 900, 40),
    ]:
        db.add(
            ChatLog(
                session_id="s",
                user_message="q",
                route="faq",
                route_confidence=0.9,
                router_name=name,
                slots={},
                retrieved_job_ids=[],
                answer_job_ids=[],
                answer="a",
                latency_ms={"route": latency, "total": latency + 1000},
                cost_usd=0,
                created_at=datetime.now(UTC) - timedelta(days=days),
            )
        )
    db.flush()
    body = client.get("/api/admin/reactions?days=7", headers=HEADERS).json()
    stats = {r["router_name"]: r for r in body["routers"]}
    assert stats["jev→llm"] == {"router_name": "jev→llm", "count": 2, "avg_latency_ms": 400.0}
    assert stats["jev"]["count"] == 1
    assert body["router_fallback_rate"] == pytest.approx(2 / 3)


def test_asset_domains_roundtrip(client):
    data = dict(
        name="s",
        base_domain="example.org",
        list_url="https://example.org/jobs",
        asset_domains=["cdn.example.org"],
    )
    response = client.post("/api/admin/sites", headers=HEADERS, json=data)
    assert response.status_code == 200
    assert response.json()["asset_domains"] == ["cdn.example.org"]
    site_id = response.json()["id"]
    data["asset_domains"] = []
    assert client.put(f"/api/admin/sites/{site_id}", headers=HEADERS, json=data).json()["asset_domains"] == []


def test_asset_domains_reject_urls(client):
    response = client.post(
        "/api/admin/sites",
        headers=HEADERS,
        json={
            "name": "s",
            "base_domain": "example.org",
            "list_url": "https://example.org/jobs",
            "asset_domains": ["https://evil.org/path"],
        },
    )
    assert response.status_code == 422


def test_crawl_unchanged_aggregation_and_pass_rate(client, db):
    run = PipelineRun()
    db.add(run)
    db.flush()
    db.add_all(
        [
            PipelineStepRun(
                run_id=run.id, step="crawl", in_count=10, out_count=4, skipped_count=1, meta={"duplicates": 5}
            ),
            PipelineStepRun(run_id=run.id, step="crawl", in_count=3, out_count=0, meta={"duplicates": 3}),
        ]
    )
    db.flush()
    data = client.get(f"/api/admin/runs/{run.id}", headers=HEADERS).json()["steps"][0]
    assert data["meta"]["duplicates"] == 8
    assert data["skipped_count"] == 1
    assert data["pass_rate"] == 0.8


def test_crawl_all_unchanged_pass_rate(client, db):
    run = PipelineRun()
    db.add(run)
    db.flush()
    db.add(PipelineStepRun(run_id=run.id, step="crawl", in_count=3, out_count=0, meta={"duplicates": 3}))
    db.flush()
    data = client.get(f"/api/admin/runs/{run.id}", headers=HEADERS).json()["steps"][0]
    assert data["pass_rate"] == 1


def test_budget_partial_survives_daily_aggregation(client, db):
    run = PipelineRun()
    db.add(run)
    db.flush()
    db.add_all(
        [
            PipelineStepRun(
                run_id=run.id,
                step="crawl",
                in_count=3,
                out_count=1,
                meta={"budget_exhausted": True, "status": "partial"},
            ),
            PipelineStepRun(
                run_id=run.id,
                step="crawl",
                in_count=1,
                out_count=1,
                meta={"budget_exhausted": False, "status": "success"},
            ),
        ]
    )
    db.flush()
    data = client.get("/api/admin/overview", headers=HEADERS).json()["steps"][0]
    assert data["status"] == "partial"
    assert data["meta"]["budget_exhausted"] is True
    assert data["failed_count"] == 0


def test_body_status_counts_are_summed(client, db):
    run = PipelineRun()
    db.add(run)
    db.flush()
    for counts in ({"text": 2, "ocr": 1, "image_blocked": 1}, {"text": 3, "empty": 1}):
        db.add(PipelineStepRun(run_id=run.id, step="parse", meta={"body_status": counts}))
    db.flush()
    step = client.get("/api/admin/overview", headers=HEADERS).json()["steps"][1]
    assert step["meta"]["body_status"] == {"text": 5, "ocr": 1, "image_blocked": 1, "empty": 1}


@pytest.mark.parametrize("legacy_exhausted", [False, True])
@pytest.mark.parametrize("new_exhausted", [False, True])
@pytest.mark.parametrize("legacy_first", [False, True])
def test_legacy_and_boolean_budget_metadata_mix(client, db, legacy_exhausted, new_exhausted, legacy_first):
    run = PipelineRun()
    db.add(run)
    db.flush()
    metas = [
        {"budget_exhausted": {"legacy": legacy_exhausted}},
        {
            "budget_exhausted": new_exhausted,
            "budget_exhausted_by_site": {"new": new_exhausted},
            "status": "partial" if new_exhausted else "success",
        },
    ]
    if not legacy_first:
        metas.reverse()
    for meta in metas:
        db.add(PipelineStepRun(run_id=run.id, step="crawl", in_count=1, out_count=1, meta=meta))
    db.flush()
    data = client.get(f"/api/admin/runs/{run.id}", headers=HEADERS).json()["steps"][0]
    exhausted = legacy_exhausted or new_exhausted
    assert data["meta"]["budget_exhausted"] is exhausted
    assert data["meta"]["budget_exhausted_by_site"] == {"legacy": legacy_exhausted, "new": new_exhausted}
    assert data["status"] == ("partial" if exhausted else "done")
    assert data["meta"]["status"] == ("partial" if exhausted else "success")


def test_crawl_resumed_after_budget_is_done_when_nothing_failed(client, db):
    site = Site(name="잡코리아", base_domain="www.jobkorea.co.kr", list_url="https://www.jobkorea.co.kr/x")
    db.add(site)
    db.flush()
    db.add(RawPosting(site_id=site.id, source_id="1", url="u1", raw_hash="h", status="indexed"))
    first, second = PipelineRun(status="partial"), PipelineRun(status="success")
    db.add_all([first, second])
    db.flush()
    db.add_all(
        [
            PipelineStepRun(
                run_id=first.id, step="crawl", in_count=40, out_count=1, meta={"budget_exhausted": True}
            ),
            PipelineStepRun(run_id=second.id, step="crawl", in_count=40, out_count=0, meta={"duplicates": 1}),
        ]
    )
    db.flush()
    crawl = client.get("/api/admin/overview", headers=HEADERS).json()["steps"][0]
    assert crawl["status"] == "done"
    assert crawl["meta"]["budget_exhausted"] is True
