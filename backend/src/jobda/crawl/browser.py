import json
from typing import Any, Literal, Protocol

import httpx
from lxml import html as lxml_html
from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from jobda.crawl.rules import CrawlBlocked
from jobda.crawl.xpath import apply_xpath


class BrowserDriver(Protocol):
    def open(self, url: str) -> None: ...
    def wait_for(self, xpath: str, timeout_sec: float) -> bool: ...
    def page_source(self) -> str: ...
    def title(self) -> str: ...
    def current_url(self) -> str: ...
    def fetch_bytes(self, url: str) -> bytes: ...
    def click(self, xpath: str) -> bool: ...
    def close(self) -> None: ...


class FakeDriver:
    def __init__(self, pages: dict[str, str], files: dict[str, bytes] | None = None):
        self.pages = pages
        self.files = files or {}
        self.opened: list[str] = []
        self._url = ""
        self.clicks: dict[str, str] = {}  # xpath -> page key the click renders
        self.clicked: list[str] = []

    def click(self, xpath: str) -> bool:
        self.clicked.append(xpath)
        target = self.clicks.get(xpath)
        if target is None:
            return False
        self._url = target
        return True

    def open(self, url: str) -> None:
        self.opened.append(url)
        self.pages[url]
        self._url = url

    def wait_for(self, xpath: str, timeout_sec: float) -> bool:
        return bool(lxml_html.fromstring(self.page_source()).xpath(xpath))

    def page_source(self) -> str:
        return self.pages[self._url]

    def title(self) -> str:
        return " ".join(apply_xpath(self.page_source(), "//title/text()"))

    def current_url(self) -> str:
        return self._url

    def fetch_bytes(self, url: str) -> bytes:
        return self.files[url]

    def close(self) -> None:
        pass


class SeleniumDriver:
    def __init__(self, headless: bool = True, page_load_timeout: float = 20):
        options = webdriver.ChromeOptions()
        options.page_load_strategy = "eager"
        options.set_capability("goog:loggingPrefs", {"performance": "ALL"})
        if headless:
            options.add_argument("--headless=new")
        for argument in ("--no-sandbox", "--disable-dev-shm-usage", "--window-size=1280,800"):
            options.add_argument(argument)
        self._driver = webdriver.Chrome(options=options)
        self._driver.set_page_load_timeout(page_load_timeout)
        # Prevent automatic iframe/image downloads from preceding application policy checks.
        self._devtools, self._connection = self._driver.start_devtools()
        self._main_frame = self._driver.execute_cdp_cmd("Page.getFrameTree", {})["frameTree"]["frame"]["id"]
        self._connection.add_callback(  # type: ignore[no-untyped-call]
            self._devtools.fetch.RequestPaused, self._handle_request
        )
        self._connection.execute(self._devtools.fetch.enable())  # type: ignore[no-untyped-call]

    def _automatic_content(self, kind: str, frame_id: str) -> bool:
        return kind in {"image", "iframe", "frame", "object", "embed", "font", "media"} or (
            kind == "document" and frame_id != self._main_frame
        )

    def _handle_request(self, request: Any) -> None:
        fetch = self._devtools.fetch
        if self._automatic_content(request.resource_type.value.lower(), request.frame_id):
            command = fetch.fail_request(
                request.request_id, self._devtools.network.ErrorReason.BLOCKED_BY_CLIENT
            )
        else:
            command = fetch.continue_request(request.request_id)
        self._connection.execute(command)  # type: ignore[no-untyped-call]

    def open(self, url: str) -> None:
        self._driver.get_log("performance")  # type: ignore[no-untyped-call]
        try:
            self._driver.get(url)
        except TimeoutException:
            # Public pages can keep analytics requests open after their DOM is ready.
            # The caller still waits for the configured XPath and checks challenge content.
            pass
        for entry in self._driver.get_log("performance"):  # type: ignore[no-untyped-call]
            message = json.loads(entry["message"])["message"]
            if message["method"] == "Network.responseReceived":
                params = message["params"]
                if params.get("type") == "Document" and params["response"]["status"] in (403, 429):
                    raise CrawlBlocked(f"document HTTP {int(params['response']['status'])}")

    def click(self, xpath: str) -> bool:
        """Click an in-page control (e.g. a pagination link handled by the site's own script)."""
        found = self._driver.find_elements(By.XPATH, xpath)
        if not found:
            return False
        self._driver.execute_script("arguments[0].click();", found[0])
        return True

    def wait_for(self, xpath: str, timeout_sec: float) -> bool:
        try:
            WebDriverWait(self._driver, timeout_sec).until(EC.presence_of_element_located((By.XPATH, xpath)))
            return True
        except TimeoutException:
            return False

    def page_source(self) -> str:
        return self._driver.page_source

    def title(self) -> str:
        return self._driver.title

    def current_url(self) -> str:
        return self._driver.current_url

    def fetch_bytes(self, url: str) -> bytes:
        cookies = httpx.Cookies()
        for cookie in self._driver.get_cookies():
            cookies.set(cookie["name"], cookie["value"], domain=cookie["domain"], path=cookie["path"])
        response = httpx.get(url, cookies=cookies, timeout=20, follow_redirects=False)
        response.raise_for_status()
        return response.content

    def close(self) -> None:
        self._driver.quit()


def make_driver(kind: Literal["fake", "selenium"], **kw: Any) -> BrowserDriver:
    if kind == "fake":
        return FakeDriver(**kw)
    return SeleniumDriver(**kw)
