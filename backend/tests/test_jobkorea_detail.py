import json
from pathlib import Path

from jobda.parse.extractor import extract_fields
from jobda.refine.regions import RegionNormalizer


def detail_fields():
    site = json.loads(Path("seeds/sites.json").read_text(encoding="utf-8"))[1]
    return next(p["fields"] for p in site["patterns"] if p["page_type"] == "detail")


def test_jobkorea_location_from_summary_outside_body_frame():
    html = """<h2>회사</h2><h1>개발</h1>
    <div data-sentry-component="JobInfoItem"><div><span>근무지역</span></div>
    <div><span>서울 강남구</span></div></div>"""
    values, _ = extract_fields(html, detail_fields(), "<div id='detail-content'>본문</div>")
    assert values.get("location") == "서울 강남구"


def test_jobkorea_dates_from_jobposting_when_application_section_missing():
    html = """<h2>회사</h2><h1>개발</h1><script type="application/ld+json">
    {"@type":"JobPosting","datePosted":"2026-11-06","validThrough":"2027-01-04T23:59"}
    </script><div><span>마감일</span><span>~1/4(월)</span></div>"""
    values, _ = extract_fields(html, detail_fields())
    assert values["posted_at"] == "2026-11-06"
    assert values["deadline"] == "2027-01-04T23:59"


def test_location_can_fall_back_to_saved_body_frame():
    values, _ = extract_fields(
        "<h1>개발</h1>", {"location": "//address", "body_frame": "//iframe"},
        "<address>경기 성남시</address>",
    )
    assert values["location"] == "경기 성남시"


def test_jobkorea_region_label_without_space():
    normalizer = RegionNormalizer([], [])
    assert normalizer.normalize("서울전지역 외 14") == ("서울", None)
    assert normalizer.normalize("경기전지역 외 12") == ("경기", None)
