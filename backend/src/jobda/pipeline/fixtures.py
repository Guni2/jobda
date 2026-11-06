"""Saved synthetic pages for the explicitly selected local fixture mode."""

import json
from pathlib import Path

from jobda.crawl.browser import FakeDriver

ROOT = Path(__file__).resolve().parents[3]


def fixture_driver() -> FakeDriver:
    pages = {}
    files = {}
    for item, prefix in zip(
        json.loads((ROOT / "seeds/fixtures.json").read_text(encoding="utf-8")),
        ("saramin", "jobkorea"),
        strict=True,
    ):
        domain = item["base_domain"]
        pages[item["list_url"]] = (ROOT / f"tests/fixtures/html/{prefix}_list.html").read_text(
            encoding="utf-8"
        )
        for i in range(1, 4):
            path = f"/zf_user/jobs/relay/view?rec_idx={i}" if prefix == "saramin" else f"/Recruit/GI_Read/{i}"
            text = (ROOT / f"tests/fixtures/html/{prefix}_detail_{i}.html").read_text(encoding="utf-8")
            pages[f"https://{domain}{path}"] = text.replace("Python 개발", "서울 강남구 Python 개발")
        files[f"https://{domain}/body.png"] = b"synthetic-image"
    return FakeDriver(pages, files)
