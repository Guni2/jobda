from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", env_file_encoding="utf-8")

    database_url: str
    llm_provider: Literal["fake", "openai"] = "fake"
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o"
    # TODO(verify-docs): Verify model token prices before using a real API key.
    openai_price_in_per_mtok: float = 2.5
    openai_price_out_per_mtok: float = 10.0
    ocr_engine: Literal["fake", "paddle"] = "fake"
    embedder: Literal["fake", "bge-m3"] = "fake"
    data_dir: Path = Path("../data")
    crawl_default_delay_sec: float = 3.0
    crawl_default_max_requests: int = 100
    crawl_cache_ttl_hours: int = 24
    daily_llm_budget_usd: float = 2.0
    admin_token: str = "dev-admin"
    cors_origins: list[str] = ["http://localhost:3000"]

    @model_validator(mode="after")
    def validate_openai_key(self) -> Self:
        if self.llm_provider == "openai" and not self.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required when LLM_PROVIDER=openai")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
