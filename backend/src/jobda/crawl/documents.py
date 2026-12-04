"""Policy-controlled documents shared by collection and read-only pattern tests."""
from dataclasses import dataclass, field
from hashlib import sha256
from urllib.parse import urljoin

import httpx
from lxml import html as lxml_html

from jobda.crawl.browser import BrowserDriver
from jobda.crawl.cache import PageCache
from jobda.crawl.rules import CrawlBlocked, CrawlPolicy, DomainNotAllowed, RobotsDisallowed, SiteConfig
from jobda.crawl.xpath import apply_xpath


class RenderWaitFailed(RuntimeError):
    pass


def make_policy(config: SiteConfig, cache: PageCache, *, fixtures: bool = False) -> CrawlPolicy:
    def load_robots(url: str) -> str:
        response = httpx.get(url, timeout=20, follow_redirects=False)
        if response.status_code == 404:
            text = "User-agent: *\nDisallow:"
        elif response.status_code != 200:
            raise CrawlBlocked(f"robots HTTP {response.status_code}")
        else:
            text = response.text
        cache.put(url, text)
        return text
    return CrawlPolicy(config, None, robots_loader=load_robots,
                       robots_cache=(lambda url: "User-agent: *\nDisallow:") if fixtures else cache.get)


@dataclass
class DetailDocument:
    html: str
    frame_html: str | None = None
    frame_url: str | None = None
    page_url: str = ""
    image_paths: list[str] = field(default_factory=list)
    skipped_images: int = 0

    @property
    def raw_hash(self) -> str:
        return sha256((self.html + "\0" + (self.frame_html or "")).encode()).hexdigest()


class DocumentFetcher:
    def __init__(
        self, driver: BrowserDriver, policy: CrawlPolicy, cache: PageCache, *, cache_only: bool = False
    ):
        self.driver, self.policy, self.cache = driver, policy, cache
        self.cache_only = cache_only
        self.last_url = ""

    def html(self, url: str, wait_for: str | None = None, *, refresh: bool = False) -> str:
        self.policy.validate_url(url)
        text = (self.cache._path(url, ".html").read_text(encoding="utf-8")
                if self.cache_only else None if refresh else self.cache.get(url))
        self.last_url = url
        if text is None:
            self.policy.before_request(url)
            self.driver.open(url)
            self.last_url = self.driver.current_url()
            self.policy.validate_url(self.last_url)
            self.policy.check_page(self.driver.page_source(), self.driver.title())
            if wait_for and not self.driver.wait_for(wait_for, 10):
                self.policy.check_page(self.driver.page_source(), self.driver.title())
                raise RenderWaitFailed("render wait failed")
            text = self.driver.page_source()
            if 'id="main-frame-error"' in text.replace("'", '"'):
                raise RuntimeError("browser network error")
            self.policy.check_page(text, self.driver.title())
            self.cache.put(url, text)
        else:
            self.policy.check_page(text, "")
        return text

    def detail(self, url: str, fields: dict[str, str], *, images: bool = True) -> DetailDocument:
        wait = fields.get("wait_for") or fields.get("body_frame") or fields.get("body")
        doc = DetailDocument(self.html(url, wait))
        doc.page_url = self.last_url  # the URL the browser actually landed on (after redirects)
        if fields.get("body_frame"):
            matches = lxml_html.fromstring(doc.html).xpath(fields["body_frame"])
            if isinstance(matches, list) and matches:
                frame = matches[0]
                src = frame.get("src") if isinstance(frame, lxml_html.HtmlElement) else str(frame)
                if src:
                    doc.frame_url = urljoin(url, src)
                    doc.frame_html = self.html(doc.frame_url, fields.get("body"))
        body_html = doc.frame_html if fields.get("body_frame") else doc.html
        if images and body_html and fields.get("body_images"):
            image_urls = dict.fromkeys(urljoin(doc.frame_url or url, image)
                                       for image in apply_xpath(body_html, fields["body_images"]))
            for image_url in image_urls:
                try:
                    self.policy.validate_url(image_url, asset=True)
                except DomainNotAllowed:
                    doc.skipped_images += 1
                    continue
                path = self.cache._path(image_url, ".img")
                expired = (
                    path.exists() and self.cache.now() - path.stat().st_mtime >= self.cache.ttl_hours * 3600
                )
                if not path.exists() or expired:
                    try:
                        self.policy.before_request(image_url, asset=True)
                    except RobotsDisallowed:
                        doc.skipped_images += 1
                        continue
                    try:
                        data = self.driver.fetch_bytes(image_url)
                    except httpx.HTTPStatusError as exc:
                        if exc.response.status_code in (403, 429):
                            raise CrawlBlocked(f"image HTTP {exc.response.status_code}") from exc
                        doc.skipped_images += 1
                        continue
                    path = self.cache.put_bytes(image_url, data, ".img")
                doc.image_paths.append(str(path))
        return doc
