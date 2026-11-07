"""Exercise pytest startup with hostile developer settings, without real credentials."""
from pathlib import Path

import pytest

from jobda.config import Settings, get_settings

pytest_plugins = ["pytester"]


def test_default_settings_are_offline():
    settings = get_settings()
    assert Settings.model_config["env_file"] is None
    assert (settings.llm_provider, settings.embedder, settings.router, settings.ocr_engine) == (
        "fake", "fake", "llm", "fake"
    )
    assert not settings.openai_api_key
    assert settings.jev_api_key is None or not settings.jev_api_key.get_secret_value()


def test_pytest_isolates_dotenv_and_restores_only_for_live(pytester, monkeypatch):
    # Synthetic values only: never copy the repository .env or developer keys.
    dotenv = pytester.path / ".env"
    dotenv.write_text(
        "DATABASE_URL=postgresql+psycopg://unused/db\nLLM_PROVIDER=openai\n"
        "EMBEDDER=bge-m3\nROUTER=jev\nOCR_ENGINE=easyocr\n"
        "OPENAI_API_KEY=synthetic-openai\nJEV_API_KEY=synthetic-jev\n",
        encoding="utf-8",
    )
    for key in ("LLM_PROVIDER", "EMBEDDER", "ROUTER", "OCR_ENGINE", "OPENAI_API_KEY", "JEV_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    original = Path(__file__).with_name("conftest.py").read_text(encoding="utf-8")
    pytester.makeconftest(
        "from jobda.config import Settings, get_settings\n"
        f"Settings.model_config['env_file'] = {str(dotenv)!r}\n"
        "get_settings.cache_clear()\nget_settings()\n" + original
    )
    pytester.makeini("[pytest]\nmarkers = live: opt-in real settings\n")
    pytester.makepyfile("""
import os
import pytest
from jobda.config import Settings, get_settings


def offline():
    s = get_settings()
    assert Settings.model_config['env_file'] is None
    assert (s.llm_provider, s.embedder, s.router, s.ocr_engine) == ('fake', 'fake', 'llm', 'fake')
    assert not s.openai_api_key
    assert s.jev_api_key is None or not s.jev_api_key.get_secret_value()
    assert os.environ['OPENAI_API_KEY'] == os.environ['JEV_API_KEY'] == ''


def test_before():
    offline()


@pytest.mark.live
def test_live():
    s = get_settings()
    assert (s.llm_provider, s.embedder, s.router, s.ocr_engine) == ('openai', 'bge-m3', 'jev', 'easyocr')
    assert bool(s.openai_api_key) and bool(s.jev_api_key)


def test_after():
    offline()
""")
    result = pytester.runpytest_subprocess("-q", "-m", "live or not live", "--tb=short")
    result.assert_outcomes(passed=3)


def test_default_chat_dependency_cannot_construct_paid_clients(db, monkeypatch):
    import httpx
    import openai

    from jobda.api.deps import get_chat_service
    from jobda.index.embedder import FakeEmbedder
    from jobda.llm.fake import FakeLLM

    def forbidden(*args, **kwargs):
        pytest.fail("Offline tests must not construct paid clients or issue HTTP requests")

    monkeypatch.setattr(openai.OpenAI, "__init__", forbidden)
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", forbidden)
    service = get_chat_service(db)
    assert isinstance(service.llm.llm, FakeLLM)
    assert isinstance(service.embedder, FakeEmbedder)
    result = service.handle("offline-check", "Python", [], None)
    assert result.route == "recommend"
