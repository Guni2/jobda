import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from jobda.api.deps import get_db
from jobda.api.main import create_app
from jobda.db import models  # noqa: F401
from jobda.db.base import Base
from jobda.db.models import Job, RawPosting, Site


@pytest.fixture(scope="session")
def test_engine():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set; PostgreSQL + pgvector required")
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        Base.metadata.create_all(connection)
    yield engine
    engine.dispose()


@pytest.fixture
def db(test_engine) -> Iterator[Session]:
    with test_engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()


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



@pytest.fixture
def client(db):
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as client:
        yield client

