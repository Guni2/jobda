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
def test_api_and_worker_share_persistent_model_cache():
    if not COMPOSE_PATH.exists():
        pytest.skip("Host Compose configuration is not copied into backend-only images")
    config = yaml.safe_load(COMPOSE_PATH.read_text(encoding="utf-8"))
    mounts = []
    for service in ("api", "worker"):
        mounts.append(next((v for v in config["services"][service]["volumes"]
                            if v.endswith(":/root/.cache/huggingface")), None))
    assert all(mounts), "Both ML consumers need a persistent Hugging Face cache"
    assert mounts[0].split(":")[0] == mounts[1].split(":")[0]
