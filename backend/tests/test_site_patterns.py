import json
from pathlib import Path
from urllib.robotparser import RobotFileParser

from lxml import etree
from sqlalchemy import select

from jobda.crawl.crawler import load_seed_sites
from jobda.crawl.robots import normalize_robots
from jobda.crawl.xpath import extract_source_id
from jobda.db.models import CrawlPattern


def test_real_seed_and_source_ids():
    rows = json.loads(Path("seeds/sites.json").read_text(encoding="utf-8"))
    for row in rows:
        assert row["list_url"] != "https://" + row["base_domain"] + "/list"
        assert row["enabled"] is True
        if "saramin" in row["base_domain"]:
            assert row["disabled_reason"] is None
            assert row["fetch_mode"] == "crawl"
        assert isinstance(row["asset_domains"], list)
        detail = next(p for p in row["patterns"] if p["page_type"] == "detail")
        if "jobkorea" in row["base_domain"]:
            assert "body_frame" in detail["fields"]
        for pattern in row["patterns"]:
            for xpath in pattern["fields"].values():
                etree.XPath(xpath)
    assert (
        extract_source_id("https://www.saramin.co.kr/zf_user/jobs/relay/view?rec_idx=55467126", "사람인")
        == "55467126"
    )
    assert extract_source_id("https://www.jobkorea.co.kr/Recruit/GI_Read/50309869", "잡코리아") == "50309869"


def test_robots_extra_blank_lines_preserve_restrictions():
    robots = "User-agent: OtherBot\r\r\nDisallow: /\r\r\n\r\r\nUser-agent: *\r\r\nDisallow: /User/\r\r\n"
    parser = RobotFileParser()
    parser.parse(normalize_robots(robots).splitlines())
    assert not parser.can_fetch("*", "https://www.jobkorea.co.kr/User/private")
    assert parser.can_fetch("*", "https://www.jobkorea.co.kr/Search/")
    assert not parser.can_fetch("OtherBot", "https://www.jobkorea.co.kr/Search/")


def test_seed_updates_existing_sites_and_versions(db):
    sites = load_seed_sites(db, Path("seeds/fixtures.json"))
    load_seed_sites(db, Path("seeds/sites.json"))
    assert sites[0].enabled
    assert sites[0].disabled_reason is None
    assert sites[0].fetch_mode == "crawl"
    assert "search" in sites[0].list_url.lower()
    patterns = db.scalars(
        select(CrawlPattern).where(CrawlPattern.site_id == sites[0].id, CrawlPattern.page_type == "list")
    ).all()
    assert len(patterns) == 2
    assert sum(p.is_active for p in patterns) == 1
    assert max(p.version for p in patterns) == 2
    load_seed_sites(db, Path("seeds/sites.json"))
    assert (
        len(
            db.scalars(
                select(CrawlPattern).where(
                    CrawlPattern.site_id == sites[0].id, CrawlPattern.page_type == "list"
                )
            ).all()
        )
        == 2
    )
