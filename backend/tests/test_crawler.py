from pathlib import Path

import pytest
from sqlalchemy import func, select

from jobda.crawl.browser import FakeDriver
from jobda.crawl.cache import PageCache
from jobda.crawl.crawler import ListPatternEmpty, crawl_site, load_seed_sites
from jobda.crawl.rules import CrawlPolicy, SiteConfig
from jobda.db.models import PipelineRun, RawPosting


@pytest.fixture
def setup_crawl(db, tmp_path):
    site = load_seed_sites(db, Path("seeds/fixtures.json"))[0]
    run = PipelineRun()
    db.add(run)
    db.flush()
    root = Path("tests/fixtures/html")
    urls = [f"https://{site.base_domain}/zf_user/jobs/relay/view?rec_idx={i}" for i in [1, 2, 3]]
    pages = {site.list_url: (root / "saramin_list.html").read_text(encoding="utf-8")}
    pages.update(
        {
            url: (root / f"saramin_detail_{i}.html").read_text(encoding="utf-8")
            for i, url in enumerate(urls, 1)
        }
    )
    driver = FakeDriver(pages, {f"https://{site.base_domain}/body.png": b"image"})
    config = SiteConfig(site.id, site.name, site.base_domain, site.list_url, 0, 100, 24)
    cache = PageCache(tmp_path, 24)
    return site, run, driver, config, cache, urls


def execute(db, setup):
    site, run, driver, config, cache, _ = setup
    return crawl_site(db, site, driver, CrawlPolicy(config, None), cache, run.id)


def test_first_page_crawl(db, setup_crawl):
    r = execute(db, setup_crawl)
    assert (r.listed, r.fetched, r.errors) == (3, 3, 0)
    assert db.scalar(select(func.count()).select_from(RawPosting)) == 3


def test_list_not_rendered(db, setup_crawl):
    setup_crawl[2].pages[setup_crawl[0].list_url] = "<html><h1>loading</h1></html>"
    with pytest.raises(ListPatternEmpty):
        execute(db, setup_crawl)


def test_blocked_stops(db, setup_crawl):
    setup_crawl[2].pages[setup_crawl[5][1]] = "<html>captcha</html>"
    r = execute(db, setup_crawl)
    assert r.blocked
    assert r.fetched == 1
    assert setup_crawl[5][2] not in setup_crawl[2].opened


def test_images_saved(db, setup_crawl):
    execute(db, setup_crawl)
    raw = db.scalar(select(RawPosting).where(RawPosting.source_id == "2"))
    assert len(raw.image_paths) == 1
    assert Path(raw.image_paths[0]).read_bytes() == b"image"


def frame_setup(db, setup):
    from jobda.db.models import CrawlPattern

    site, _, driver, _, _, urls = setup
    pattern = db.scalar(
        select(CrawlPattern).where(CrawlPattern.site_id == site.id, CrawlPattern.page_type == "detail")
    )
    pattern.fields = pattern.fields | {
        "body_frame": "//iframe",
        "body": "//article",
        "body_images": "//article//img/@src",
    }
    for i, url in enumerate(urls, 1):
        driver.pages[url] += f'<iframe src="/frame/{i}"></iframe>'
        driver.pages[f"https://{site.base_domain}/frame/{i}"] = (
            '<article>실제 본문<img src="/body.png"></article>'
        )
    return pattern


def test_frame_body_saved_and_parsed(db, setup_crawl):
    from jobda.config import Settings
    from jobda.db.models import ParsedPosting
    from jobda.parse.ocr.fake import FakeOCR
    from jobda.parse.step import parse_step
    from jobda.pipeline.runner import Deps

    frame_setup(db, setup_crawl)
    assert execute(db, setup_crawl).fetched == 3
    raw = db.scalar(select(RawPosting).where(RawPosting.source_id == "1"))
    assert "실제 본문" in Path(raw.frame_html_path).read_text(encoding="utf-8")
    deps = Deps(Settings(), None, FakeOCR(), None, None)
    assert parse_step(db, setup_crawl[1], deps).out_count == 3
    parsed = db.scalar(select(ParsedPosting).where(ParsedPosting.raw_id == raw.id))
    assert parsed.fields["body"] == "실제 본문"
    assert parsed.fields["company"] == "회사1"


def test_frame_requests_share_delay_budget(db, setup_crawl):
    from dataclasses import replace

    frame_setup(db, setup_crawl)
    site, run, driver, config, cache, urls = setup_crawl
    sleeps = []
    policy = CrawlPolicy(
        replace(config, request_delay_sec=3, max_requests_per_run=3),
        None,
        clock=lambda: 0,
        sleep=sleeps.append,
    )
    result = crawl_site(db, site, driver, policy, cache, run.id)
    assert driver.opened == [site.list_url, urls[0], f"https://{site.base_domain}/frame/1"]
    assert policy.requests_made == 3
    assert sleeps == [3, 3]
    assert result.fetched == 0  # 이미지 요청 전 예산 소진


def test_frame_robots_disallowed(db, setup_crawl):
    frame_setup(db, setup_crawl)
    site, run, driver, config, cache, _ = setup_crawl
    policy = CrawlPolicy(config, "User-agent: *\nDisallow: /frame/")
    result = crawl_site(db, site, driver, policy, cache, run.id)
    assert result.skipped_robots == 3
    assert not any("/frame/" in url for url in driver.opened)


def test_asset_hosts_allowed_and_skipped(db, setup_crawl):
    from dataclasses import replace

    site, run, driver, config, cache, urls = setup_crawl
    site.asset_domains = ["cdn.example.org"]
    for url in urls:
        driver.pages[url] += (
            '<div class="body"><img src="https://cdn.example.org/a.png"><img src="https://evil.org/a.png"></div>'
        )
    driver.files["https://cdn.example.org/a.png"] = b"cdn"
    policy = CrawlPolicy(replace(config, asset_domains=("cdn.example.org",)), None)
    result = crawl_site(db, site, driver, policy, cache, run.id)
    assert result.fetched == 3
    assert result.skipped_images == 3
    raw = db.scalar(select(RawPosting).where(RawPosting.source_id == "1"))
    assert Path(raw.image_paths[0]).read_bytes() == b"cdn"


def test_external_frame_rejected_without_request(db, setup_crawl):
    frame_setup(db, setup_crawl)
    setup_crawl[2].pages[setup_crawl[5][0]] = '<iframe src="https://evil.org/frame"></iframe>'
    result = execute(db, setup_crawl)
    assert result.errors == 1
    assert result.fetched == 2
    assert not any("evil.org" in u for u in setup_crawl[2].opened)


def test_image_403_stops_site(db, setup_crawl, monkeypatch):
    import httpx

    def blocked(url):
        response = httpx.Response(403, request=httpx.Request("GET", url))
        response.raise_for_status()

    monkeypatch.setattr(setup_crawl[2], "fetch_bytes", blocked)
    result = execute(db, setup_crawl)
    assert result.blocked == "image HTTP 403"
    assert setup_crawl[5][2] not in setup_crawl[2].opened


def test_partial_site_failure_keeps_saved_counts(db, setup_crawl, monkeypatch, tmp_path):
    import httpx

    from jobda.config import Settings
    from jobda.pipeline import steps
    from jobda.pipeline.runner import Deps

    site, run, driver, _, _, urls = setup_crawl
    site.request_delay_sec = 0
    original = driver.open

    def open_url(url):
        if url == urls[1]:
            raise httpx.ReadTimeout("test timeout")
        original(url)

    monkeypatch.setattr(driver, "open", open_url)
    monkeypatch.setattr(steps, "make_policy", lambda config, cache, **kw: CrawlPolicy(config, None))
    result = steps.crawl_step(
        db, run, Deps(Settings(data_dir=tmp_path), lambda: driver, None, None, None), site.name
    )
    assert result.in_count == 3
    assert result.out_count == db.scalar(select(func.count()).select_from(RawPosting)) == 2
    assert result.failed_count == 1


def test_budget_exhaustion_is_partial_run_and_step(db, setup_crawl, monkeypatch, tmp_path):
    from jobda.api.admin import step_views
    from jobda.config import Settings
    from jobda.db.models import PipelineStepRun
    from jobda.pipeline import steps
    from jobda.pipeline.runner import Deps, run_pipeline

    site, _, driver, _, _, _ = setup_crawl
    site.max_requests_per_run = 2
    site.request_delay_sec = 0
    monkeypatch.setitem(
        steps.STEP_REGISTRY, "crawl", lambda db, run, deps: steps.crawl_step(db, run, deps, site.name)
    )
    monkeypatch.setattr(steps, "make_policy", lambda config, cache, **kw: CrawlPolicy(config, None))
    run = run_pipeline(db, ["crawl"], Deps(Settings(data_dir=tmp_path), lambda: driver, None, None, None))
    row = db.scalar(select(PipelineStepRun).where(PipelineStepRun.run_id == run.id))
    assert run.status == "partial"
    assert row.meta["status"] == "partial"
    assert row.meta["budget_exhausted"] is True
    assert (row.in_count, row.out_count, row.failed_count) == (3, 1, 0)
    assert step_views([row])[0].status == "partial"


def _with_page_param(db, site, param="Page"):
    from jobda.db.models import CrawlPattern

    listing = db.scalar(
        select(CrawlPattern).where(
            CrawlPattern.site_id == site.id,
            CrawlPattern.page_type == "list",
            CrawlPattern.is_active.is_(True),
        )
    )
    listing.fields = {**listing.fields, "page_param": param}
    db.flush()


def test_page_url_sets_or_replaces_the_page_parameter():
    from jobda.crawl.crawler import page_url

    base = "https://www.jobkorea.co.kr/Recruit/JobList?dutyCtgr=10031&menucode=duty"
    assert page_url(base, "Page", 1) == base
    assert page_url(base, "Page", 3) == base + "&Page=3"
    assert page_url(base + "&Page=2", "Page", 4) == base + "&Page=4"


def test_max_pages_reads_later_list_pages_and_dedups(db, setup_crawl):
    from jobda.crawl.crawler import page_url

    site, run, driver, config, cache, urls = setup_crawl
    _with_page_param(db, site)
    extra = f"https://{site.base_domain}/zf_user/jobs/relay/view?rec_idx=4"
    root = Path("tests/fixtures/html")
    list_html = (root / "saramin_list.html").read_text(encoding="utf-8")
    # Page 2 repeats posting 3 and adds posting 4.
    driver.pages[page_url(site.list_url, "Page", 2)] = list_html.replace("rec_idx=1", "rec_idx=4").replace(
        "rec_idx=2", "rec_idx=3"
    )
    driver.pages[extra] = (
        (root / "saramin_detail_1.html").read_text(encoding="utf-8").replace("백엔드", "프론트엔드")
    )
    r = crawl_site(db, site, driver, CrawlPolicy(config, None), cache, run.id, max_pages=2)
    assert (r.listed, r.fetched, r.errors) == (4, 4, 0)
    assert page_url(site.list_url, "Page", 2) in driver.opened


def test_without_page_param_only_the_first_page_is_read(db, setup_crawl):
    site, run, driver, config, cache, urls = setup_crawl
    r = crawl_site(db, site, driver, CrawlPolicy(config, None), cache, run.id, max_pages=3)
    assert r.listed == 3
    assert driver.opened.count(site.list_url) == 1


def test_list_pages_stop_when_a_page_adds_nothing_new(db, setup_crawl):
    from jobda.crawl.crawler import page_url

    site, run, driver, config, cache, urls = setup_crawl
    _with_page_param(db, site)
    driver.pages[page_url(site.list_url, "Page", 2)] = driver.pages[site.list_url]
    r = crawl_site(db, site, driver, CrawlPolicy(config, None), cache, run.id, max_pages=5)
    assert r.listed == 3
    assert page_url(site.list_url, "Page", 3) not in driver.opened


# Duplicate rule (user decision 2026-11-07): a detail page whose URL is already stored is skipped
# at crawl time, without opening it again, even if the posting changed since.
def test_rerun_skips_stored_detail_urls_without_opening_them(db, setup_crawl):
    execute(db, setup_crawl)
    opened = len(setup_crawl[2].opened)
    r = execute(db, setup_crawl)
    assert (r.fetched, r.duplicates) == (0, 3)
    assert len(setup_crawl[2].opened) == opened


def test_stored_url_is_skipped_even_when_content_changed(db, setup_crawl):
    execute(db, setup_crawl)
    site, run, driver, config, cache, urls = setup_crawl
    for path in cache.root.iterdir():
        path.unlink()
    driver.pages[urls[0]] += "changed"
    r = execute(db, setup_crawl)
    assert (r.fetched, r.duplicates) == (0, 3)
    assert urls[0] not in driver.opened[-3:]


def test_redirect_to_a_stored_detail_page_is_a_duplicate(db, setup_crawl, monkeypatch):
    site, run, driver, config, cache, urls = setup_crawl
    execute(db, setup_crawl)
    alias = f"https://{site.base_domain}/zf_user/jobs/relay/view?rec_idx=9"
    driver.pages[site.list_url] = driver.pages[site.list_url].replace("rec_idx=1", "rec_idx=9")
    for path in cache.root.iterdir():
        path.unlink()
    original = driver.open

    def open_url(url):
        original(urls[0] if url == alias else url)

    monkeypatch.setattr(driver, "open", open_url)
    r = execute(db, setup_crawl)
    assert r.fetched == 0 and r.duplicates == 3
    assert db.scalar(select(RawPosting).where(RawPosting.source_id == "9")) is None


def test_previously_failed_posting_is_retried(db, setup_crawl):
    execute(db, setup_crawl)
    raw = db.scalar(select(RawPosting).where(RawPosting.source_id == "1"))
    raw.status, raw.crawl_status = "failed", "skipped_robots"
    db.flush()
    r = execute(db, setup_crawl)
    assert (r.fetched, r.duplicates) == (1, 2)
    assert raw.status == "fetched"


def test_crawl_step_reports_duplicates(db, setup_crawl, monkeypatch, tmp_path):
    from jobda.config import Settings
    from jobda.pipeline import steps
    from jobda.pipeline.runner import Deps

    site, run, driver, _, _, _ = setup_crawl
    site.request_delay_sec = 0
    monkeypatch.setattr(steps, "make_policy", lambda config, cache, **kw: CrawlPolicy(config, None))
    deps = Deps(Settings(data_dir=tmp_path), lambda: driver, None, None, None)
    assert steps.crawl_step(db, run, deps, site.name).out_count == 3
    result = steps.crawl_step(db, run, deps, site.name)
    assert (result.out_count, result.meta["duplicates"], result.skipped_count) == (0, 3, 0)


def _with_page_click(db, site, template="//a[@data-page='{page}']"):
    from jobda.db.models import CrawlPattern

    listing = db.scalar(
        select(CrawlPattern).where(
            CrawlPattern.site_id == site.id,
            CrawlPattern.page_type == "list",
            CrawlPattern.is_active.is_(True),
        )
    )
    listing.fields = {**listing.fields, "page_click": template}
    db.flush()


def test_click_pagination_reads_pages_the_browser_renders_by_script(db, setup_crawl):
    site, run, driver, config, cache, urls = setup_crawl
    _with_page_click(db, site)
    root = Path("tests/fixtures/html")
    list_html = (root / "saramin_list.html").read_text(encoding="utf-8")
    # Page 1 shows a link to page 2; page 2 has no further page link.
    driver.pages[site.list_url] = list_html + '<a data-page="2">2</a>'
    driver.pages["list#2"] = list_html.replace("rec_idx=1", "rec_idx=4").replace("rec_idx=2", "rec_idx=5")
    driver.clicks = {"//a[@data-page='2']": "list#2"}
    for i in (4, 5):
        driver.pages[f"https://{site.base_domain}/zf_user/jobs/relay/view?rec_idx={i}"] = (
            root / "saramin_detail_1.html"
        ).read_text(encoding="utf-8")
    policy = CrawlPolicy(config, None)
    r = crawl_site(db, site, driver, policy, cache, run.id, max_pages=3)
    assert (r.listed, r.fetched, r.errors) == (5, 5, 0)
    assert driver.clicked == ["//a[@data-page='2']"]
    # page 1 open + one click for page 2 + 5 details + the shared body image (downloaded once);
    # the missing page-3 link costs nothing
    assert policy.requests_made == 1 + 1 + 5 + 1


def test_click_pagination_opens_page_one_live_even_when_cached(db, setup_crawl):
    site, run, driver, config, cache, urls = setup_crawl
    _with_page_click(db, site)
    cache.put(site.list_url, driver.pages[site.list_url])
    driver.clicks = {}
    crawl_site(db, site, driver, CrawlPolicy(config, None), cache, run.id, max_pages=2)
    assert driver.opened[0] == site.list_url
