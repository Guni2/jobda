import pytest

from jobda.crawl.browser import FakeDriver, SeleniumDriver


def test_fake_page_and_wait():
    driver = FakeDriver({"https://example.com": "<html><title>채용</title><a>공고</a></html>"})
    driver.open("https://example.com")
    assert "공고" in driver.page_source()
    assert driver.title() == "채용"
    assert driver.current_url() == "https://example.com"
    assert driver.opened == ["https://example.com"]
    assert driver.wait_for("//a", 10)
    assert not driver.wait_for("//h1", 0)
    driver.close()


def test_missing_url():
    with pytest.raises(KeyError):
        FakeDriver({}).open("https://example.com")


def test_fake_bytes():
    assert FakeDriver({}, {"image": b"abc"}).fetch_bytes("image") == b"abc"


@pytest.mark.parametrize("status", [403, 429])
def test_navigation_block_status_stops(status):
    import json
    from types import SimpleNamespace

    from jobda.crawl.rules import CrawlBlocked
    browser = SeleniumDriver.__new__(SeleniumDriver)
    entry = {"message": json.dumps({"message": {"method": "Network.responseReceived", "params": {
        "type": "Document", "response": {"status": status, "url": "https://example.com"}}}})}
    logs = [[], [entry]]
    browser._driver = SimpleNamespace(get=lambda url: None, get_log=lambda kind: logs.pop(0))
    with pytest.raises(CrawlBlocked, match=str(status)):
        browser.open("https://example.com")


def test_navigation_network_error_is_not_cached(tmp_path):
    from jobda.crawl.cache import PageCache
    from jobda.crawl.documents import DocumentFetcher
    from jobda.crawl.rules import CrawlPolicy, SiteConfig
    driver = FakeDriver({"https://example.com":
                         '<html><body id="main-frame-error">ERR_EMPTY_RESPONSE</body></html>'})
    policy = CrawlPolicy(SiteConfig(1, "s", "example.com", "https://example.com", 0, 100, 24), None)
    cache = PageCache(tmp_path, 24)
    with pytest.raises(RuntimeError, match="browser network error"):
        DocumentFetcher(driver, policy, cache).html("https://example.com")
    assert cache.get("https://example.com") is None


@pytest.mark.live
def test_selenium_about_blank():
    driver = SeleniumDriver()
    try:
        driver.open("about:blank")
        assert driver.current_url() == "about:blank"
    finally:
        driver.close()
