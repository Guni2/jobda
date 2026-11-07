"""Official API collection, sharing raw posting and funnel semantics with the crawler."""

import json
from dataclasses import dataclass
from hashlib import sha256

from sqlalchemy import select
from sqlalchemy.orm import Session

from jobda.crawl.crawler import CrawlResult
from jobda.crawl.saramin_api import ApiQuotaExceeded, JobSearchClient, SaraminApiError
from jobda.db.models import RawPosting, Site


@dataclass
class ApiCollectResult(CrawlResult):
    site_error: str | None = None


def api_collect(
    db: Session, site: Site, client: JobSearchClient, run_id: int, max_pages: int
) -> ApiCollectResult:
    result = ApiCollectResult()
    for start in range(max_pages):
        try:
            jobs = client.fetch_page(start, 100)
        except ApiQuotaExceeded:
            result.blocked = "api_quota"
            break
        except SaraminApiError as exc:
            result.errors += 1
            result.site_error = type(exc).__name__
            break
        result.listed += len(jobs)
        if not jobs:
            break
        for job in jobs:
            if str(job.get("active")) != "1":
                continue
            source_id = str(job["id"])
            raw = db.scalar(
                select(RawPosting).where(RawPosting.site_id == site.id, RawPosting.source_id == source_id)
            )
            if raw is not None and raw.status != "failed":
                result.duplicates += 1
                continue
            if raw is None:
                raw = RawPosting(site_id=site.id, source_id=source_id)
                db.add(raw)
            raw.url = job["url"]
            raw.api_payload = job
            raw.raw_hash = sha256(json.dumps(job, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            raw.html_path = raw.frame_html_path = None
            raw.image_paths = []
            raw.crawl_status, raw.status, raw.error = "ok", "fetched", None
            raw.run_id = run_id
            raw.duplicate_of = None
            db.flush()
            result.fetched += 1
    db.flush()
    return result
