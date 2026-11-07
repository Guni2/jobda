import json
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobda.crawl.browser import BrowserDriver
from jobda.crawl.cache import PageCache
from jobda.crawl.documents import DocumentFetcher, RenderWaitFailed
from jobda.crawl.rules import CrawlBlocked, CrawlPolicy, RequestBudgetExceeded, RobotsDisallowed
from jobda.crawl.xpath import extract_links, extract_source_id
from jobda.db.models import CrawlPattern, RawPosting, Site


@dataclass
class CrawlResult:
    listed: int = 0
    fetched: int = 0
    duplicates: int = 0
    skipped_robots: int = 0
    skipped_images: int = 0
    budget_exhausted: bool = False
    errors: int = 0
    blocked: str | None = None


class ListPatternEmpty(Exception):
    def __init__(self, result: CrawlResult):
        self.result = result
        super().__init__("List pattern returned no job links after waiting 10 seconds")


def page_url(list_url: str, param: str, page: int) -> str:
    """List URL for ``page``; page 1 keeps the registered URL so its cache entry is reused."""
    if page == 1:
        return list_url
    parts = urlsplit(list_url)
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k != param]
    return urlunsplit(parts._replace(query=urlencode(query + [(param, str(page))], safe="%")))


def crawl_site(
    db: Session, site: Site, driver: BrowserDriver, policy: CrawlPolicy, cache: PageCache, run_id: int,
    max_pages: int = 1,
) -> CrawlResult:
    """Crawl list pages 1..max_pages (only when the list pattern names a page parameter), then details."""
    result = CrawlResult()
    patterns = db.scalars(
        select(CrawlPattern).where(CrawlPattern.site_id == site.id, CrawlPattern.is_active.is_(True))
    ).all()
    by_type = {pattern.page_type: pattern for pattern in patterns}
    listing = by_type["list"]
    detail = by_type["detail"]
    fetcher = DocumentFetcher(driver, policy, cache)
    try:
        html = fetcher.html(site.list_url, listing.fields["job_link"])
    except RenderWaitFailed as exc:
        result.errors = 1
        raise ListPatternEmpty(result) from exc
    links = extract_links(html, listing.fields["job_link"], site.list_url)
    if not links:
        result.errors = 1
        raise ListPatternEmpty(result)
    unique = {extract_source_id(url, site.name): url for url in reversed(links)}
    urls = list(reversed(list(unique.items())))
    param = listing.fields.get("page_param") or ""
    for page in range(2, max_pages + 1) if param else ():
        url_n = page_url(site.list_url, param, page)
        try:
            page_html = fetcher.html(url_n, listing.fields["job_link"])
            more = extract_links(page_html, listing.fields["job_link"], url_n)
        except RenderWaitFailed:
            break
        except RequestBudgetExceeded:
            result.budget_exhausted = True
            break
        new = [(sid, u) for u in more if (sid := extract_source_id(u, site.name)) not in unique]
        if not new:
            break  # past the last page, or the site ignores the page parameter
        for sid, u in new:
            if sid not in unique:
                unique[sid] = u
                urls.append((sid, u))
    result.listed = len(urls)
    for source_id, url in urls:
        raw = db.scalar(
            select(RawPosting).where(RawPosting.site_id == site.id, RawPosting.source_id == source_id)
        )
        if raw is not None and raw.status != "failed":
            # Already collected detail URL: skip without opening it again (no request spent).
            result.duplicates += 1
            continue
        try:
            doc = fetcher.detail(url, detail.fields)
            landed = extract_source_id(doc.page_url, site.name) if doc.page_url else source_id
            if landed != source_id and db.scalar(select(RawPosting.id).where(
                    RawPosting.site_id == site.id, RawPosting.source_id == landed,
                    RawPosting.status != "failed")) is not None:
                result.duplicates += 1  # the link redirected to a detail page we already have
                continue
            result.skipped_images += doc.skipped_images
            image_paths = [Path(path).as_posix() for path in doc.image_paths]
            if raw is None:
                raw = RawPosting(site_id=site.id, source_id=source_id, url=url, raw_hash=doc.raw_hash)
                db.add(raw)
            raw.raw_hash = doc.raw_hash
            raw.html_path = cache._path(url, ".html").as_posix()
            raw.frame_html_path = cache._path(doc.frame_url, ".html").as_posix() if doc.frame_url else None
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
            result.budget_exhausted = True
            break
        except Exception:
            # Preserve already collected records and their counters, and try the next listed posting.
            result.errors += 1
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
        site.disabled_reason = item.get("disabled_reason")
        site.asset_domains = item.get("asset_domains", [])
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
