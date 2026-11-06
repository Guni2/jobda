from datetime import date, timedelta

import pytest
from sqlalchemy import select, text

from jobda.db.models import Job, JobChunk, RawPosting, Site
from jobda.index.embedder import FakeEmbedder
from jobda.search.filters import SearchFilters, apply_filters
from jobda.search.hybrid import rrf_merge
from jobda.search.keyword import keyword_search
from jobda.search.vector import Hit, vector_search


@pytest.fixture
def add_job(db):
    site = Site(name="site", base_domain="site", list_url="u")
    db.add(site)
    db.flush()
    count = [0]

    def add(**overrides):
        count[0] += 1
        raw = RawPosting(site_id=site.id, source_id=str(count[0]), url="u", raw_hash="h", status="indexed")
        db.add(raw)
        db.flush()
        values = dict(
            company="A",
            title="백엔드",
            job_category="백엔드",
            location_sido="서울",
            location_sigungu="강남구",
            career_type="신입",
            required_skills=["Python"],
            deadline=None,
            source_url="https://site/1",
        )
        job = Job(raw_id=raw.id, site_id=site.id, **(values | overrides))
        db.add(job)
        db.flush()
        return job

    return add


def test_filter_excludes_other_region_and_expired(db, add_job):
    today = date(2026, 11, 6)
    good = add_job(deadline=today)
    add_job(location_sido="부산")
    add_job(deadline=today - timedelta(days=1))
    add_job(career_type="경력", career_min=5)
    stmt = apply_filters(
        select(Job), SearchFilters(sido="서울", sigungu="강남구", career_years=0, today=today)
    )
    assert db.scalars(stmt).all() == [good]


def test_null_deadline_included(db, add_job):
    job = add_job()
    assert job in db.scalars(apply_filters(select(Job), SearchFilters())).all()


def test_experience_employment(db, add_job):
    good = add_job(career_type="경력", career_min=2, employment_type="정규직")
    add_job(career_type="경력", career_min=5, employment_type="정규직")
    add_job(career_type="무관", employment_type="계약직")
    stmt = apply_filters(select(Job), SearchFilters(career_years=3, employment_type="정규직"))
    assert db.scalars(stmt).all() == [good]


def test_strict_filter_still_returns(db, add_job):
    e = FakeEmbedder()
    query = e.embed(["Python"])[0]
    wanted = []
    for i in range(200):
        job = add_job(location_sigungu="강남구" if i >= 197 else "송파구")
        if i >= 197:
            wanted.append(job.id)
        vector = e.embed(["other"])[0] if i >= 197 else query
        db.add(
            JobChunk(
                job_id=job.id, content="body", chunk_type="summary", embedding=vector, embed_model="fake"
            )
        )
    db.flush()
    db.execute(
        text(
            "CREATE INDEX IF NOT EXISTS test_chunks_hnsw ON job_chunks "
            "USING hnsw (embedding vector_cosine_ops)"
        )
    )
    db.execute(text("SET LOCAL enable_seqscan=off"))
    hits = vector_search(db, query, SearchFilters(sido="서울", sigungu="강남구"), k=20)
    assert set(h.job_id for h in hits) == set(wanted)


def test_keyword_overlap_and_unique_chunk_hits(db, add_job):
    job = add_job(required_skills=["Python", "SQL"])
    e = FakeEmbedder()
    for kind in ("summary", "requirements"):
        db.add(
            JobChunk(
                job_id=job.id,
                content="Python",
                chunk_type=kind,
                embedding=e.embed(["Python"])[0],
                embed_model="fake",
            )
        )
    db.flush()
    assert keyword_search(db, ["Python", "SQL"], SearchFilters())[0].score == 2
    assert len(vector_search(db, e.embed(["Python"])[0], SearchFilters())) == 1


def test_rrf_order():
    a, b = [Hit(1, 0.9), Hit(2, 0.8)], [Hit(2, 3), Hit(3, 2)]
    assert [h.job_id for h in rrf_merge([a, b])] == [2, 1, 3]
