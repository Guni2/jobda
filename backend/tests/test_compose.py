from pathlib import Path

import pytest
import yaml

COMPOSE_PATH = Path(__file__).resolve().parents[2] / "docker-compose.yml"


def test_compose_up_does_not_implicitly_crawl():
    if not COMPOSE_PATH.is_file():
        pytest.skip("Host Compose configuration is not included in backend-only images")
    compose = yaml.safe_load(COMPOSE_PATH.read_text(encoding="utf-8"))
    # The one-shot worker must only run when explicitly targeted with compose run.
    assert compose["services"]["worker"]["profiles"] == ["manual"]
