"""Read Saramin's public search and posting HTML without executing its application scripts."""
from collections.abc import Callable
from typing import cast
from urllib.parse import parse_qs, urljoin, urlsplit

import httpx
from lxml import html

from jobda.crawl.browser import BrowserDriver, SeleniumDriver
from jobda.crawl.rules import CrawlBlocked


def site_driver(domain: str, factory: Callable[[], BrowserDriver]) -> BrowserDriver:
    if domain == "www.saramin.co.kr" and factory is SeleniumDriver:
        return SaraminHtmlDriver()
    return factory()


class SaraminHtmlDriver:
    def __init__(self) -> None:
        self._client = httpx.Client(timeout=25, follow_redirects=False)
        self._url = ""
        self._html = ""
        self._cards: dict[str, str] = {}

    def _get(self, url: str) -> httpx.Response:
        response = self._client.get(url)
        if response.status_code in (403, 429):
            raise CrawlBlocked(f"HTTP {response.status_code}")
        response.raise_for_status()
        return response

    def open(self, url: str) -> None:
        response = self._get(url)
        self._url = str(response.url)
        self._html = response.text
        document = html.fromstring(self._html)
        posting = parse_qs(urlsplit(url).query).get("rec_idx", [])
        if not posting:
            cards = cast(list[html.HtmlElement], document.xpath(
                "//div[contains(concat(' ',normalize-space(@class),' '),' item_recruit ')]"))
            for card in cards:
                href = str(card.xpath("string(.//h2[contains(concat(' ',normalize-space(@class),' '),"
                                      "' job_tit ')]/a/@href)"))
                ids = parse_qs(urlsplit(urljoin(url, href)).query).get("rec_idx")
                if ids:
                    self._cards[ids[0]] = html.tostring(card, encoding="unicode")
        elif posting[0] in self._cards:
            # Keep the matching search card with the detail HTML: the initial detail
            # document exposes a summary, while the card carries separate company/title fields.
            body = document.find("body")
            if body is not None:
                card = html.fromstring(self._cards[posting[0]])
                card.set("data-jobda-source", "search-card")
                body.append(card)
                self._html = html.tostring(document, encoding="unicode")

    def wait_for(self, xpath: str, timeout_sec: float) -> bool:
        return bool(html.fromstring(self._html).xpath(xpath))

    def page_source(self) -> str:
        return self._html

    def current_url(self) -> str:
        return self._url

    def title(self) -> str:
        return str(html.fromstring(self._html).xpath("string(//title)"))

    def fetch_bytes(self, url: str) -> bytes:
        return self._get(url).content

    def click(self, xpath: str) -> bool:
        return False  # Public search pagination uses the recruitPage URL parameter.

    def close(self) -> None:
        self._client.close()
