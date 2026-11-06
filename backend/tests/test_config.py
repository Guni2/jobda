import pytest

from jobda.config import Settings


def test_openai_without_key_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        Settings(database_url="postgresql+psycopg://x/y", _env_file=None)  # type: ignore[call-arg]


def test_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    s = Settings(database_url="postgresql+psycopg://x/y", _env_file=None)  # type: ignore[call-arg]
    assert (s.llm_provider, s.crawl_default_delay_sec, s.crawl_default_max_requests) == ("fake", 3.0, 100)
