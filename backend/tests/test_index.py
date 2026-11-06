import math
import shutil
from pathlib import Path

from sqlalchemy import select

import jobda.pipeline.steps  # noqa: F401
from jobda.config import Settings
from jobda.crawl.crawler import load_seed_sites
from jobda.db.models import Job, JobChunk, RawPosting
from jobda.index.chunker import chunk_job
from jobda.index.embedder import FakeEmbedder
from jobda.index.indexer import index_step
from jobda.pipeline.runner import build_deps, run_pipeline


def test_chunk_empty_preferences():
    j = Job(
        company="A",
        title="개발자",
        job_category="백엔드",
        location_sido="서울",
        location_sigungu="강남구",
        career_type="신입",
        required_skills=["Python"],
        responsibilities="개발",
        requirements="Python",
        preferences="",
    )
    assert [c.chunk_type for c in chunk_job(j)] == ["summary", "responsibilities", "requirements"]


def test_fake_vectors():
    e = FakeEmbedder()
    a, b, c = e.embed(["Python SQL", "Python", "unrelated"])
    assert len(a) == 1024
    assert a == e.embed(["Python SQL"])[0]
    assert math.sqrt(sum(x * x for x in a)) == __import__("pytest").approx(1)
    assert sum(x * y for x, y in zip(a, b, strict=True)) > sum(x * y for x, y in zip(a, c, strict=True))
    assert e.embed([""])[0][0] == 1


def test_fixture_pipeline_no_network(db, tmp_path, monkeypatch):
    import httpx

    monkeypatch.setattr(httpx, "get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("network")))
    shutil.copytree(Path("../data/ref"), tmp_path / "ref")
    (tmp_path / ".fixture-mode").touch()
    settings = Settings(database_url="postgresql+psycopg://x/y", data_dir=tmp_path)
    sites = load_seed_sites(db, Path("seeds/fixtures.json"))
    for site in sites:
        site.request_delay_sec = 0
    db.commit()
    deps = build_deps(settings)
    run = run_pipeline(db, ["crawl", "parse", "dedup", "refine", "index"], deps)
    assert run.status == "success"
    jobs = db.scalars(select(Job)).all()
    assert len(jobs) == 3
    assert all(r.status in ("indexed", "duplicate") for r in db.scalars(select(RawPosting)))
    n = len(db.scalars(select(JobChunk)).all())
    assert n == sum(len(chunk_job(j)) for j in jobs)
    raw = db.get(RawPosting, jobs[0].raw_id)
    raw.status = "refined"
    index_step(db, run, deps)
    assert len(db.scalars(select(JobChunk)).all()) == n
