import json
from pathlib import Path

import httpx
import pytest

from jobda.crawl.rules import CrawlBlocked
from jobda.crawl.saramin_html import SaraminHtmlDriver
from jobda.parse.extractor import extract_fields


def test_detail_combines_only_its_own_card_with_the_public_summary(monkeypatch):
    seed = json.loads(Path("seeds/sites.json").read_text(encoding="utf-8"))[0]
    fields = seed["patterns"][1]["fields"]
    card = """<div class="item_recruit"><h2 class="job_tit">
      <a href="/jobs/view?rec_idx={id}">Title {id}</a></h2>
      <strong class="corp_name"><a>Company {id}</a></strong>
      <div class="job_condition"><span>Seoul</span></div></div>"""
    listing = "<html><body>" + card.format(id=1) + card.format(id=2) + "</body></html>"
    detail = "<html><head><meta property='og:description' content='Summary'></head><body></body></html>"
    responses = iter([listing, detail])
    driver = SaraminHtmlDriver()
    monkeypatch.setattr(driver, "_get", lambda url: httpx.Response(
        200, text=next(responses), request=httpx.Request("GET", url)))
    try:
        driver.open(seed["list_url"])
        driver.open("https://www.saramin.co.kr/jobs/view?rec_idx=2")
        values, _ = extract_fields(driver.page_source(), fields)
        assert (values["company"], values["title"], values["location"], values["body"]) == (
            "Company 2", "Title 2", "Seoul", "Summary")
    finally:
        driver.close()


def test_http_block_stops_collection(monkeypatch):
    driver = SaraminHtmlDriver()
    monkeypatch.setattr(driver._client, "get", lambda url: httpx.Response(429))
    try:
        with pytest.raises(CrawlBlocked, match="429"):
            driver.open("https://www.saramin.co.kr/zf_user/search")
    finally:
        driver.close()


def test_company_list_variant_can_be_reparsed_from_its_detail_html():
    seed = json.loads(Path("seeds/sites.json").read_text(encoding="utf-8"))[0]
    fields = seed["patterns"][1]["fields"]
    source = """<html><head><meta property="og:title" content="[Example] Engineer - 사람인">
        <meta property="og:description" content="Description"></head><body></body></html>"""
    values, _ = extract_fields(source, fields)
    assert (values["company"], values["title"], values["body"]) == ("Example", "Engineer", "Description")
