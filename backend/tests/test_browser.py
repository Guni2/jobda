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


def test_failed_render_wait_does_not_poison_cache(tmp_path):
    from jobda.crawl.cache import PageCache
    from jobda.crawl.documents import DocumentFetcher
    from jobda.crawl.rules import CrawlPolicy, SiteConfig
    url = "https://example.com"
    driver = FakeDriver({url: "<html>loading</html>"})
    cache = PageCache(tmp_path, 24)
    policy = CrawlPolicy(SiteConfig(1, "s", "example.com", url, 0, 100, 24), None)
    fetcher = DocumentFetcher(driver, policy, cache)
    with pytest.raises(RuntimeError, match="render wait failed"):
        fetcher.html(url, "//a")
    assert cache.get(url) is None
    driver.pages[url] = "<html><a>ready</a></html>"
    assert "ready" in fetcher.html(url, "//a")
    assert len(driver.opened) == 2


@pytest.mark.parametrize("kind", ["image", "iframe", "frame", "object", "embed", "font", "media"])
def test_browser_automatic_images_and_frames_are_blocked(kind):
    driver = SeleniumDriver.__new__(SeleniumDriver)
    driver._main_frame = "main"
    assert driver._automatic_content(kind, "main")
    assert driver._automatic_content("document", "child-frame")
    assert not driver._automatic_content("document", "main")
    for allowed in ("script", "stylesheet", "xhr", "fetch"):
        assert not driver._automatic_content(allowed, "main")


@pytest.mark.live
def test_browser_only_explicitly_opens_frames_and_images():
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread
    requests = []
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append(self.path)
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b'<html><body><h1>ready</h1><img src="/auto-image">'
                             b'<iframe src="/auto-frame"></iframe></body></html>')
        def log_message(self, *args):
            pass
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    driver = SeleniumDriver()
    root = f"http://127.0.0.1:{server.server_port}"
    try:
        driver.open(root + "/")
        assert driver.wait_for("//iframe", 3)
        assert "/auto-frame" not in requests
        assert "/auto-image" not in requests
        driver.open(root + "/auto-frame")
        assert driver.wait_for("//h1", 3)
        assert "/auto-frame" in requests
        assert driver.fetch_bytes(root + "/explicit-image")
        assert "/explicit-image" in requests
    finally:
        driver.close()
        server.shutdown()
        server.server_close()


@pytest.mark.live
def test_selenium_about_blank():
    driver = SeleniumDriver()
    try:
        driver.open("about:blank")
        assert driver.current_url() == "about:blank"
    finally:
        driver.close()
