import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from jobda.db.models import Job, JobChunk, RawPosting, Site


def test_raw_posting_unique_per_site(db):
    site = Site(name="사람인", base_domain="www.saramin.co.kr", list_url="https://www.saramin.co.kr/x")
    db.add(site)
    db.flush()
    for _ in range(2):
        db.add(
            RawPosting(
                site_id=site.id, source_id="1", url="u", raw_hash="h", status="fetched", crawl_status="ok"
            )
        )
    with pytest.raises(IntegrityError):
        db.flush()


def test_job_chunk_vector_roundtrip(db):
    site = Site(name="사람인", base_domain="www.saramin.co.kr", list_url="https://www.saramin.co.kr/x")
    db.add(site)
    db.flush()
    raw = RawPosting(site_id=site.id, source_id="1", url="u", raw_hash="h")
    db.add(raw)
    db.flush()
    job = Job(
        raw_id=raw.id,
        site_id=site.id,
        company="회사",
        title="개발자",
        job_category="개발",
        career_type="무관",
        source_url="u",
    )
    db.add(job)
    db.flush()
    chunk = JobChunk(
        job_id=job.id,
        chunk_type="summary",
        content="개발자",
        embedding=[1.0] + [0.0] * 1023,
        embed_model="fake",
    )
    db.add(chunk)
    db.flush()
    db.expire_all()
    saved = db.scalar(select(JobChunk).where(JobChunk.id == chunk.id))
    assert saved is not None
    assert len(saved.embedding) == 1024
    assert float(saved.embedding[0]) == 1.0
