import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from jobda.crawl.xpath import extract_links


def jobkorea():
    return next(s for s in json.loads(Path("seeds/sites.json").read_text(encoding="utf-8"))
                if s["base_domain"] == "www.jobkorea.co.kr")


def test_seed_it_category_first_page():
    site = jobkorea()
    url = urlparse(site["list_url"])
    assert url.path == "/Recruit/JobList"
    assert parse_qs(url.query) == {"dutyCtgr":["10031"], "menucode":["duty"]}
    listing = next(p for p in site["patterns"] if p["page_type"] == "list")
    assert listing["sample_url"] == site["list_url"]
    assert site.get("request_delay_sec", 3.) == 3.
    assert site.get("max_requests_per_run", 100) == 100


def test_category_xpath_excludes_ads_navigation_and_duplicate_company_links():
    site = jobkorea()
    xpath = next(p for p in site["patterns"] if p["page_type"] == "list")["fields"]["job_link"]
    # Synthetic DOM with the observed public category page structure; no harvested body data.
    page = '''<html><aside><a href="/Recruit/GI_Read/999">advertisement</a></aside>
      <div id="dev-gi-list"><table><tbody><tr>
        <td><a href="/Recruit/GI_Read/123">company</a></td>
        <td class="tplTit"><strong><a class="link normalLog" href="/Recruit/GI_Read/123">title</a>
        </strong></td></tr><tr><td class="tplTit"><strong>
        <a href="/Recruit/GI_Read/456">second title</a></strong></td></tr></tbody></table>
        <a href="/Recruit/JobList?page=2">next page</a></div></html>'''
    assert extract_links(page, xpath, site["list_url"]) == [
        "https://www.jobkorea.co.kr/Recruit/GI_Read/123",
        "https://www.jobkorea.co.kr/Recruit/GI_Read/456",
    ]
