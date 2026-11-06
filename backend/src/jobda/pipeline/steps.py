from datetime import UTC, datetime

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from jobda.crawl.cache import PageCache
from jobda.crawl.crawler import crawl_site
from jobda.crawl.robots import normalize_robots
from jobda.crawl.rules import CrawlBlocked, CrawlPolicy, SiteConfig
from jobda.db.models import PipelineRun, Site
from jobda.index.indexer import index_step
from jobda.parse.step import parse_step
from jobda.pipeline.runner import STEP_REGISTRY, Deps, StepResult
from jobda.refine.dedup import dedup_step
from jobda.refine.refiner import refine_step


def crawl_step(db: Session, run: PipelineRun, deps: Deps, site_name: str | None = None) -> StepResult:
    stmt = select(Site).where(Site.enabled.is_(True)).order_by(Site.id)
    if site_name:
        stmt = stmt.where(Site.name == site_name)
    result = StepResult(0, 0, meta={"by_site": {}, "listed": 0, "blocked": {}})
    for site in db.scalars(stmt).all():
        fixture_mode = (deps.settings.data_dir / ".fixture-mode").exists()
        cache_root = "fixtures" if fixture_mode else "raw"
        cache = PageCache(deps.settings.data_dir / cache_root / str(site.id), site.cache_ttl_hours)
        robots_url = f"https://{site.base_domain}/robots.txt"
        robots = ("User-agent: *\nDisallow:" if (deps.settings.data_dir / ".fixture-mode").exists()
                  else cache.get(robots_url))
        if robots is None:
            response = httpx.get(robots_url, timeout=20, follow_redirects=False)
            if response.status_code in (403, 429):
                result.failed_count += 1
                result.meta["blocked"][site.name] = str(response.status_code)
                continue
            response.raise_for_status()
            robots = response.text
            cache.put(robots_url, robots)
        policy = CrawlPolicy(SiteConfig.from_model(site), normalize_robots(robots))
        site.robots_checked_at = datetime.now(UTC)
        site.robots_allowed = policy._robots.can_fetch("*", site.list_url) if policy._robots else False
        driver = deps.driver_factory()
        try:
            crawled = crawl_site(db, site, driver, policy, cache, run.id)
            result.in_count += crawled.listed
            result.out_count += crawled.fetched
            result.failed_count += crawled.errors + int(crawled.blocked is not None)
            result.skipped_count += crawled.unchanged + crawled.skipped_robots
            result.meta["by_site"][site.name] = crawled.fetched
            result.meta["listed"] += crawled.listed
            if crawled.blocked:
                result.meta["blocked"][site.name] = crawled.blocked
        except CrawlBlocked as exc:
            result.failed_count += 1
            result.meta["blocked"][site.name] = exc.reason
        finally:
            driver.close()
    return result


STEP_REGISTRY["crawl"] = crawl_step


STEP_REGISTRY["parse"] = parse_step


STEP_REGISTRY["dedup"] = dedup_step

STEP_REGISTRY["refine"] = refine_step

STEP_REGISTRY["index"] = index_step
