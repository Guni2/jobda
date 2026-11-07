from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobda.crawl.api_collect import api_collect
from jobda.crawl.cache import PageCache
from jobda.crawl.crawler import crawl_site
from jobda.crawl.documents import make_policy
from jobda.crawl.rules import CrawlBlocked, RequestBudgetExceeded, RobotsDisallowed, SiteConfig
from jobda.crawl.saramin_api import SaraminApiError
from jobda.db.models import PipelineRun, Site
from jobda.index.indexer import index_step
from jobda.parse.step import parse_step
from jobda.pipeline.runner import STEP_REGISTRY, Deps, StepResult
from jobda.refine.dedup import dedup_step
from jobda.refine.refiner import refine_step


def crawl_step(
    db: Session, run: PipelineRun, deps: Deps, site_name: str | None = None, max_pages: int = 1
) -> StepResult:
    stmt = select(Site).where(Site.enabled.is_(True)).order_by(Site.id)
    if site_name:
        stmt = stmt.where(Site.name == site_name)
    result = StepResult(0, 0, meta={"by_site": {}, "listed": 0, "blocked": {}, "duplicates": 0,
                                  "budget_exhausted": False})
    for site in db.scalars(stmt).all():
        if site.fetch_mode == "api":
            try:
                assert deps.saramin_client_factory is not None
                collected = api_collect(db, site, deps.saramin_client_factory(site), run.id, max_pages)
                result.in_count += collected.listed
                result.out_count += collected.fetched
                result.failed_count += collected.errors
                if collected.site_error:
                    result.meta.setdefault("site_errors", {})[site.name] = collected.site_error
                result.meta["listed"] += collected.listed
                result.meta["duplicates"] += collected.duplicates
                result.meta["by_site"][site.name] = collected.fetched
                if collected.blocked:
                    result.meta["blocked"][site.name] = collected.blocked
                    result.status = "partial"
            except SaraminApiError as exc:
                result.failed_count += 1
                result.meta.setdefault("site_errors", {})[site.name] = type(exc).__name__
            continue
        fixture_mode = (deps.settings.data_dir / ".fixture-mode").exists()
        cache_root = "fixtures" if fixture_mode else "raw"
        cache = PageCache(deps.settings.data_dir / cache_root / str(site.id), site.cache_ttl_hours)
        policy = make_policy(SiteConfig.from_model(site), cache, fixtures=fixture_mode)
        driver = deps.driver_factory()
        try:
            crawled = crawl_site(db, site, driver, policy, cache, run.id, max_pages=max_pages)
            result.in_count += crawled.listed
            result.out_count += crawled.fetched
            result.failed_count += crawled.errors + int(crawled.blocked is not None)
            result.skipped_count += crawled.skipped_robots
            result.meta["duplicates"] += crawled.duplicates
            result.meta["by_site"][site.name] = crawled.fetched
            result.meta["listed"] += crawled.listed
            result.meta["skipped_images"] = result.meta.get("skipped_images", 0) + crawled.skipped_images
            result.meta.setdefault("budget_exhausted_by_site", {})[site.name] = crawled.budget_exhausted
            if crawled.budget_exhausted:
                result.meta["budget_exhausted"] = True
                result.status = "partial"
            if crawled.blocked:
                result.meta["blocked"][site.name] = crawled.blocked
        except CrawlBlocked as exc:
            result.failed_count += 1
            result.meta["blocked"][site.name] = exc.reason
        except RequestBudgetExceeded:
            result.meta["budget_exhausted"] = True
            result.meta.setdefault("budget_exhausted_by_site", {})[site.name] = True
            result.status = "partial"
        except RobotsDisallowed:
            result.skipped_count += 1
            result.meta["skipped_robots"] = result.meta.get("skipped_robots", 0) + 1
        except Exception as exc:
            result.failed_count += 1
            result.meta.setdefault("site_errors", {})[site.name] = type(exc).__name__
        finally:
            site.robots_checked_at = datetime.now(UTC)
            site.robots_allowed = policy._robots.can_fetch("*", site.list_url) if policy._robots else False
            driver.close()
    return result


STEP_REGISTRY["crawl"] = crawl_step


STEP_REGISTRY["parse"] = parse_step


STEP_REGISTRY["dedup"] = dedup_step

STEP_REGISTRY["refine"] = refine_step

STEP_REGISTRY["index"] = index_step
