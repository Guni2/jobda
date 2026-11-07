import pytest

from jobda.crawl.rules import (
    CrawlBlocked,
    CrawlPolicy,
    DomainNotAllowed,
    RequestBudgetExceeded,
    RobotsDisallowed,
    SiteConfig,
)


def site(delay=0.0, maximum=100):
    return SiteConfig(1, "사람인", "www.saramin.co.kr", "https://www.saramin.co.kr/list", delay, maximum, 24)


def test_waits_between_requests():
    slept = []
    t = [0.0]
    p = CrawlPolicy(site(delay=3.0), None, clock=lambda: t[0], sleep=slept.append)
    p.before_request("https://www.saramin.co.kr/a")
    t[0] = 1.0
    p.before_request("https://www.saramin.co.kr/b")
    assert slept == [pytest.approx(2.0)]


@pytest.mark.parametrize("url", ["https://evil.com", "https://www.saramin.co.kr.evil.com/a"])
def test_other_domain_rejected(url):
    p = CrawlPolicy(site(), None)
    with pytest.raises(DomainNotAllowed):
        p.before_request(url)
    assert p.requests_made == 0


def test_robots_disallow():
    p = CrawlPolicy(site(), "User-agent: *\nDisallow: /zf_user/jobs/relay")
    with pytest.raises(RobotsDisallowed):
        p.before_request("https://www.saramin.co.kr/zf_user/jobs/relay/view")
    assert p.requests_made == 0


def test_budget():
    p = CrawlPolicy(site(maximum=2), None)
    p.before_request("https://www.saramin.co.kr/a")
    p.before_request("https://www.saramin.co.kr/b")
    with pytest.raises(RequestBudgetExceeded):
        p.before_request("https://www.saramin.co.kr/c")
    assert p.requests_made == 2


@pytest.mark.parametrize(
    "marker", ["reCAPTCHA", "자동입력 방지", "Access Denied", "Too Many Requests", "403 Forbidden"]
)
def test_captcha_detected(marker):
    with pytest.raises(CrawlBlocked):
        CrawlPolicy(site(), None).check_page(f"<html>{marker}</html>", "")


def test_asset_robots_are_per_host_and_share_budget():
    from dataclasses import replace
    calls, sleeps = [], []
    def robots(url):
        calls.append(url)
        return "User-agent: *\nDisallow: /private" if "cdn." in url else "User-agent: *\nDisallow:"
    p = CrawlPolicy(replace(site(delay=3, maximum=4), asset_domains=("cdn.example.org",)), None,
                    clock=lambda: 0, sleep=sleeps.append, robots_loader=robots)
    p.before_request("https://www.saramin.co.kr/a")
    with pytest.raises(RobotsDisallowed):
        p.before_request("https://cdn.example.org/private.png", asset=True)
    p.before_request("https://cdn.example.org/ok.png", asset=True)
    assert calls == ["https://www.saramin.co.kr/robots.txt", "https://cdn.example.org/robots.txt"]
    assert p.requests_made == 4
    assert sleeps == [3, 3, 3]
    with pytest.raises(RequestBudgetExceeded):
        p.before_request("https://cdn.example.org/next.png", asset=True)
    with pytest.raises(DomainNotAllowed):
        p.before_request("https://cdn.example.org/detail")


def test_cached_robots_consumes_no_slot_or_delay(tmp_path, monkeypatch):
    from jobda.crawl.cache import PageCache
    from jobda.crawl.documents import make_policy

    cache = PageCache(tmp_path, 24)
    cache.put("https://www.saramin.co.kr/robots.txt", "User-agent: *\nDisallow:")
    p = make_policy(site(delay=3, maximum=1), cache)
    sleeps = []
    p.clock, p.sleep = lambda: 0, sleeps.append
    p.before_request("https://www.saramin.co.kr/a")
    assert p.requests_made == 1
    assert sleeps == []


def test_network_robots_consumes_slot_and_delay(tmp_path, monkeypatch):
    import httpx

    from jobda.crawl.cache import PageCache
    from jobda.crawl.documents import make_policy

    calls, sleeps = [], []
    def get(url, **kw):
        calls.append(url)
        return httpx.Response(200, text="User-agent: *\nDisallow:")
    monkeypatch.setattr(httpx, "get", get)
    p = make_policy(site(delay=3, maximum=2), PageCache(tmp_path, 24))
    p.clock, p.sleep = lambda: 0, sleeps.append
    p.before_request("https://www.saramin.co.kr/a")
    assert calls == ["https://www.saramin.co.kr/robots.txt"]
    assert p.requests_made == 2
    assert sleeps == [3]
