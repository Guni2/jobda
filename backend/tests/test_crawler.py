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


def test_rerun_unchanged(db, setup_crawl):
    execute(db, setup_crawl)
    opened = len(setup_crawl[2].opened)
    r = execute(db, setup_crawl)
    assert (r.fetched, r.unchanged) == (0, 3)
    assert len(setup_crawl[2].opened) == opened


def test_changed_html_resets_status(db, setup_crawl):
    execute(db, setup_crawl)
    site, run, driver, config, cache, urls = setup_crawl
    raw = db.scalar(select(RawPosting).where(RawPosting.source_id == "1"))
    raw.status = "indexed"
    db.flush()
    for path in cache.root.iterdir():
        path.unlink()
    driver.pages[urls[0]] += "changed"
    r = execute(db, setup_crawl)
    assert r.fetched == 1
    assert raw.status == "fetched"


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
