import json
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from urllib.parse import urljoin

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobda.crawl.browser import BrowserDriver
from jobda.crawl.cache import PageCache
from jobda.crawl.rules import CrawlBlocked, CrawlPolicy, RequestBudgetExceeded, RobotsDisallowed
from jobda.crawl.xpath import apply_xpath, extract_links, extract_source_id
from jobda.db.models import CrawlPattern, RawPosting, Site


@dataclass
class CrawlResult:
    listed: int = 0
    fetched: int = 0
    unchanged: int = 0
    skipped_robots: int = 0
    errors: int = 0
    blocked: str | None = None


class ListPatternEmpty(Exception):
    def __init__(self, result: CrawlResult):
        self.result = result
        super().__init__("List pattern returned no job links after waiting 10 seconds")


def crawl_site(
    db: Session, site: Site, driver: BrowserDriver, policy: CrawlPolicy, cache: PageCache, run_id: int
) -> CrawlResult:
    result = CrawlResult()
    patterns = db.scalars(
        select(CrawlPattern).where(CrawlPattern.site_id == site.id, CrawlPattern.is_active.is_(True))
    ).all()
    by_type = {pattern.page_type: pattern for pattern in patterns}
    listing = by_type["list"]
    detail = by_type["detail"]
    html = cache.get(site.list_url)
    if html is None:
        policy.before_request(site.list_url)
        driver.open(site.list_url)
        if not driver.wait_for(listing.fields["job_link"], 10):
            result.errors = 1
            raise ListPatternEmpty(result)
        html = driver.page_source()
        policy.check_page(html, driver.title())
        cache.put(site.list_url, html)
    links = extract_links(html, listing.fields["job_link"], site.list_url)
    if not links:
        result.errors = 1
        raise ListPatternEmpty(result)
    unique = {extract_source_id(url, site.name): url for url in reversed(links)}
    urls = list(reversed(list(unique.items())))
    result.listed = len(urls)
    for source_id, url in urls:
        raw = db.scalar(
            select(RawPosting).where(RawPosting.site_id == site.id, RawPosting.source_id == source_id)
        )
        try:
            html = cache.get(url)
            if html is None:
                policy.before_request(url)
                driver.open(url)
                html = driver.page_source()
                policy.check_page(html, driver.title())
                cache.put(url, html)
            else:
                policy.check_page(html, "")
            raw_hash = sha256(html.encode()).hexdigest()
            image_paths: list[str] = []
            if detail.fields.get("body_images"):
                for image in apply_xpath(html, detail.fields["body_images"]):
                    image_url = urljoin(url, image)
                    path = cache.root / (__import__("hashlib").sha1(image_url.encode()).hexdigest() + ".img")
                    if not path.exists() or cache.now() - path.stat().st_mtime >= cache.ttl_hours * 3600:
                        policy.before_request(image_url)
                        data = driver.fetch_bytes(image_url)
                        path = cache.put_bytes(image_url, data, ".img")
                    image_paths.append(str(path))
            if raw is None:
                raw = RawPosting(site_id=site.id, source_id=source_id, url=url, raw_hash=raw_hash)
                db.add(raw)
            elif raw.raw_hash == raw_hash:
                result.unchanged += 1
                continue
            raw.raw_hash = raw_hash
            raw.html_path = str(cache.put(url, html))
            raw.image_paths = image_paths
            raw.status = "fetched"
            raw.crawl_status = "ok"
            raw.pattern_version = detail.version
            raw.run_id = run_id
            raw.error = None
            result.fetched += 1
        except RobotsDisallowed:
            if raw is None:
                raw = RawPosting(site_id=site.id, source_id=source_id, url=url, raw_hash="")
                db.add(raw)
            raw.crawl_status = "skipped_robots"
            raw.status = "failed"
            raw.run_id = run_id
            result.skipped_robots += 1
        except CrawlBlocked as exc:
            result.blocked = exc.reason
            break
        except RequestBudgetExceeded:
            break
    db.flush()
    return result


def load_seed_sites(db: Session, path: Path) -> list[Site]:
    sites: list[Site] = []
    for item in json.loads(path.read_text(encoding="utf-8")):
        site = db.scalar(select(Site).where(Site.base_domain == item["base_domain"]))
        if site is None:
            site = Site(name=item["name"], base_domain=item["base_domain"], list_url=item["list_url"])
            db.add(site)
            db.flush()
        site.name = item["name"]
        site.list_url = item["list_url"]
        site.enabled = item.get("enabled", True)
        for pattern in item["patterns"]:
            versions = list(
                db.scalars(
                    select(CrawlPattern).where(
                        CrawlPattern.site_id == site.id,
                        CrawlPattern.page_type == pattern["page_type"],
                    )
                )
            )
            active = next((p for p in versions if p.is_active), None)
            sample_url = pattern.get("sample_url", site.list_url)
            if active is not None and active.fields == pattern["fields"] and active.sample_url == sample_url:
                continue
            for old in versions:
                old.is_active = False
            db.flush()
            db.add(
                CrawlPattern(
                    site_id=site.id,
                    page_type=pattern["page_type"],
                    version=max((p.version for p in versions), default=0) + 1,
                    fields=pattern["fields"],
                    sample_url=sample_url,
                    is_active=True,
                )
            )
        sites.append(site)
    db.flush()
    return sites
