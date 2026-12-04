"""First-page field diagnostics; only the caller's explicit --save writes a summary."""
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobda.crawl.browser import BrowserDriver
from jobda.crawl.cache import PageCache
from jobda.crawl.documents import DocumentFetcher
from jobda.crawl.rules import CrawlBlocked, CrawlPolicy, RequestBudgetExceeded
from jobda.crawl.saramin_html import SaraminHtmlDriver
from jobda.crawl.xpath import apply_xpath, extract_links, extract_source_id
from jobda.db.models import CrawlPattern, Site
from jobda.parse.extractor import TEXT_FIELDS, extract_fields

TEST_FIELDS = (*TEXT_FIELDS, "body_images")


@dataclass
class PatternTestResult:
    rows: list[dict[str, Any]] = field(default_factory=list)
    tested: int = 0
    blocked: str | None = None
    error: str | None = None
    budget_exhausted: bool = False

    def summary(self) -> dict[str, Any]:
        total = len(self.rows)
        counts = {name: sum(bool(row["fields"].get(name)) for row in self.rows) for name in TEST_FIELDS}
        return {
            "checked_at": datetime.now(UTC).isoformat(), "total": total, "tested": self.tested,
            "all_success": sum(all(row["fields"].get(name) for name in TEST_FIELDS) for row in self.rows),
            "fields": {name: {"success": n, "failed": total - n,
                              "rate": round(n / total * 100, 2) if total else 0}
                       for name, n in counts.items()},
            "blocked": self.blocked, "error": self.error, "budget_exhausted": self.budget_exhausted,
        }


def active_patterns(db: Session, site: Site) -> dict[str, CrawlPattern]:
    return {p.page_type: p for p in db.scalars(select(CrawlPattern).where(
        CrawlPattern.site_id == site.id, CrawlPattern.is_active.is_(True)))}


def test_site_patterns(
    db: Session, site: Site, driver: BrowserDriver, policy: CrawlPolicy, cache: PageCache,
    *, cache_only: bool = False,
) -> PatternTestResult:
    result = PatternTestResult()
    if site.fetch_mode == "api":
        result.error = "API sites do not use crawl patterns"
        return result
    patterns = active_patterns(db, site)
    fetcher = DocumentFetcher(driver, policy, cache, cache_only=cache_only)
    try:
        listing = fetcher.html(site.list_url, patterns["list"].fields["job_link"],
                               refresh=isinstance(driver, SaraminHtmlDriver))
        urls = extract_links(listing, patterns["list"].fields["job_link"], site.list_url)
    except Exception as exc:
        result.error = type(exc).__name__
        result.blocked = exc.reason if isinstance(exc, CrawlBlocked) else None
        result.budget_exhausted = isinstance(exc, RequestBudgetExceeded)
        return result
    unique = {extract_source_id(url, site.name): url for url in reversed(urls)}
    urls = list(reversed(list(unique.values())))
    if not urls:
        result.error = "목록 패턴에 일치하는 공고 없음"
    fields = patterns["detail"].fields
    stopped: str | None = None
    for url in urls:
        row: dict[str, Any] = {"url": url, "source_id": extract_source_id(url, site.name), "fields": {}}
        result.rows.append(row)
        if stopped:
            row["error"] = stopped
            continue
        try:
            doc = fetcher.detail(url, fields, images=False)
            values, _ = extract_fields(doc.html, fields, doc.frame_html)
            body_html = doc.frame_html if fields.get("body_frame") else doc.html
            values["body_images"] = "\n".join(apply_xpath(body_html, fields["body_images"])) \
                if body_html and fields.get("body_images") else ""
            row["fields"] = values
            result.tested += 1
        except CrawlBlocked as exc:
            result.blocked = exc.reason
            stopped = row["error"] = "차단: " + exc.reason
        except RequestBudgetExceeded:
            result.budget_exhausted = True
            stopped = row["error"] = "요청 예산 소진"
        except Exception as exc:
            row["error"] = type(exc).__name__
    return result


def format_result(result: PatternTestResult) -> str:
    lines = ["공고 ID | " + " | ".join(TEST_FIELDS) + " | 오류"]
    for row in result.rows:
        lines.append(row["source_id"] + " | " + " | ".join(
            ("성공 " + row["fields"][name].replace("\n", " ")[:28]) if row["fields"].get(name) else "실패"
            for name in TEST_FIELDS) + " | " + row.get("error", ""))
    summary = result.summary()
    lines.append(
        f"{summary['total']}건 중 {summary['all_success']}건 전체 성공 · 실제 검사 {result.tested}건")
    for name, counts in summary["fields"].items():
        lines.append(f"{name}: {counts['success']}/{summary['total']} 성공 ({counts['rate']}%)"
                     f" · {counts['failed']}건 실패")
    if result.blocked or result.error or result.budget_exhausted:
        lines.append(f"중단: {result.blocked or result.error or '요청 예산 소진'}")
    return "\n".join(lines)
