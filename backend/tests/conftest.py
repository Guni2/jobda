import os
from collections.abc import Iterator

import httpx
import openai
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from jobda.config import Settings, get_settings
from jobda.db import models  # noqa: F401
from jobda.db.base import Base
from jobda.db.models import Job, RawPosting, Site

_OFFLINE_ENV = {
    "LLM_PROVIDER": "fake",
    "EMBEDDER": "fake",
    "ROUTER": "llm",
    "OCR_ENGINE": "fake",
    "OPENAI_API_KEY": "",
    "JEV_API_KEY": "",
    "SARAMIN_API_KEY": "",
}
_LIVE_SETTINGS = pytest.StashKey[tuple[object, dict[str, str | None]]]()


def pytest_configure(config):
    # Run before collection: API/CLI imports can populate the settings cache.
    original_env = {key: os.environ.get(key) for key in (*_OFFLINE_ENV, "DATABASE_URL")}
    config.stash[_LIVE_SETTINGS] = (Settings.model_config.get("env_file"), original_env)
    patch = pytest.MonkeyPatch()
    patch.setitem(Settings.model_config, "env_file", None)
    for key, value in _OFFLINE_ENV.items():
        patch.setenv(key, value)
    patch.setenv("DATABASE_URL", os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://unused/test"))
    get_settings.cache_clear()
    config.add_cleanup(patch.undo)
    config.add_cleanup(get_settings.cache_clear)


@pytest.fixture(scope="session", autouse=True)
def isolated_session_settings(request):
    yield request.config.stash[_LIVE_SETTINGS]
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def isolated_test_settings(request, isolated_session_settings):
    get_settings.cache_clear()
    with pytest.MonkeyPatch.context() as patch:
        if request.node.get_closest_marker("live"):
            env_file, original_env = isolated_session_settings
            patch.setitem(Settings.model_config, "env_file", env_file)
            for key, value in original_env.items():
                if value is None:
                    patch.delenv(key, raising=False)
                else:
                    patch.setenv(key, value)
        else:
            def forbidden(*args, **kwargs):
                pytest.fail("Offline test attempted a real HTTP request or OpenAI client construction")

            # ASGI/MockTransport stay available; actual HTTP and paid clients fail closed.
            patch.setattr(httpx.HTTPTransport, "handle_request", forbidden)
            patch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", forbidden)
            patch.setattr(openai.OpenAI, "__init__", forbidden)
            patch.setattr(openai.AsyncOpenAI, "__init__", forbidden)
        try:
            yield
        finally:
            get_settings.cache_clear()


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
    from jobda.api.deps import get_db
    from jobda.api.main import create_app

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as client:
        yield client

