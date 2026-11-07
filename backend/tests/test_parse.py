import sys
from hashlib import sha1
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from jobda.config import Settings
from jobda.crawl.crawler import load_seed_sites
from jobda.db.models import ParsedPosting, PipelineRun, RawPosting
from jobda.parse.extractor import extract_fields
from jobda.parse.ocr.fake import FakeOCR
from jobda.parse.step import parse_step
from jobda.pipeline.runner import Deps


def test_extract_fields():
    html = Path("tests/fixtures/html/saramin_detail_1.html").read_text(encoding="utf-8")
    fields, missing = extract_fields(
        html, {"company": "//div[@class='company']", "title": "//h1", "deadline": "//time[@class='deadline']"}
    )
    assert fields["company"] == "회사1"
    assert fields["title"] == "개발자1"
    assert fields["deadline"] == "2026-12-31"
    assert missing == []


def setup_raw(db, tmp_path, html):
    site = load_seed_sites(db, Path("seeds/fixtures.json"))[0]
    run = PipelineRun()
    db.add(run)
    db.flush()
    path = tmp_path / "detail.html"
    path.write_text(html, encoding="utf-8")
    image = tmp_path / "image.png"
    image.write_bytes(b"image")
    raw = RawPosting(
        site_id=site.id,
        source_id="1",
        url="u",
        raw_hash="h",
        html_path=str(path),
        image_paths=[str(image)],
        pattern_version=1,
    )
    db.add(raw)
    db.flush()
    deps = Deps(
        Settings(database_url="postgresql+psycopg://x/y"),
        None,
        FakeOCR({sha1(b"image").hexdigest(): "OCR 결과"}),
        None,
        None,
    )
    return raw, run, deps


def test_missing_required_marks_failed(db, tmp_path):
    raw, run, deps = setup_raw(db, tmp_path, "<html><h1>개발자</h1></html>")
    result = parse_step(db, run, deps)
    assert raw.status == "failed"
    assert raw.error == "missing: company"
    assert result.failed_count == 1


def test_ocr_and_rerun(db, tmp_path):
    html = Path("tests/fixtures/html/saramin_detail_2.html").read_text(encoding="utf-8")
    raw, run, deps = setup_raw(db, tmp_path, html)
    result = parse_step(db, run, deps)
    parsed = db.scalar(select(ParsedPosting).where(ParsedPosting.raw_id == raw.id))
    assert result.out_count == 1
    assert raw.status == "parsed"
    assert parsed.text_from_ocr == "OCR 결과"
    assert parse_step(db, run, deps).in_count == 0


def test_paddle_disables_onednn(monkeypatch):
    from jobda.parse.ocr.paddle import PaddleOCREngine

    options = {}
    def factory(**kwargs):
        options.update(kwargs)
        return object()
    monkeypatch.setitem(sys.modules, "paddleocr", SimpleNamespace(PaddleOCR=factory))
    PaddleOCREngine()
    assert options["enable_mkldnn"] is False


def test_robots_skipped_before_reading_html(db, tmp_path):
    raw, run, deps = setup_raw(db, tmp_path, "<h1>title</h1>")
    raw.crawl_status = "skipped_robots"
    result = parse_step(db, run, deps)
    assert result.skipped_count == 1
    assert result.in_count == 0
    assert db.scalar(select(ParsedPosting).where(ParsedPosting.raw_id == raw.id)) is None

def test_easyocr_adapter(monkeypatch):
    from jobda.parse.ocr.easyocr import EasyOCREngine
    rows = [([], "백엔드", .8), ([], "개발자", 1.0)]
    reader = SimpleNamespace(readtext=lambda image: rows)
    monkeypatch.setitem(sys.modules, "easyocr", SimpleNamespace(Reader=lambda *a, **k: reader))
    result = EasyOCREngine().extract(b"image")
    assert result.text == "백엔드\n개발자"
    assert result.confidence == .9


@pytest.mark.parametrize(("body", "images", "saved", "ocr", "status"), [
    ("본문", True, True, "OCR", "text"),
    ("", True, True, "OCR", "ocr"),
    ("", True, False, "", "image_blocked"),
    ("", False, False, "", "empty"),
    ("", True, True, "", "empty"),
])
def test_body_status_is_saved_and_counted(db, tmp_path, body, images, saved, ocr, status):
    html = '<div class="company">A</div><h1>개발자</h1><div class="body">' + body
    html += '<img src="https://forbidden.example/body.png">' if images else ""
    html += '</div>'
    raw, run, deps = setup_raw(db, tmp_path, html)
    raw.image_paths = raw.image_paths if saved else []
    deps.ocr = FakeOCR({sha1(b"image").hexdigest(): ocr})
    result = parse_step(db, run, deps)
    parsed = db.scalar(select(ParsedPosting).where(ParsedPosting.raw_id == raw.id))
    assert parsed.meta["body_status"] == status
    assert result.meta["body_status"][status] == 1
    assert result.out_count == 1
