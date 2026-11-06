import time
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

from jobda.db.models import Site


@dataclass(frozen=True)
class SiteConfig:
    id: int
    name: str
    base_domain: str
    list_url: str
    request_delay_sec: float
    max_requests_per_run: int
    cache_ttl_hours: int

    @classmethod
    def from_model(cls, site: Site) -> "SiteConfig":
        return cls(
            site.id,
            site.name,
            site.base_domain,
            site.list_url,
            site.request_delay_sec,
            site.max_requests_per_run,
            site.cache_ttl_hours,
        )


class CrawlBlocked(Exception):
    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


class RequestBudgetExceeded(Exception):
    pass


class RobotsDisallowed(Exception):
    pass


class DomainNotAllowed(Exception):
    pass


class CrawlPolicy:
    def __init__(
        self,
        site: SiteConfig,
        robots_txt: str | None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.site = site
        self.clock = clock
        self.sleep = sleep
        self.requests_made = 0
        self._last_request: float | None = None
        self._robots: RobotFileParser | None = None
        if robots_txt is not None:
            self._robots = RobotFileParser()
            self._robots.parse(robots_txt.splitlines())

    def before_request(self, url: str) -> None:
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or parsed.hostname != self.site.base_domain:
            raise DomainNotAllowed(url)
        if self._robots is not None and not self._robots.can_fetch("*", url):
            raise RobotsDisallowed(url)
        if self.requests_made >= self.site.max_requests_per_run:
            raise RequestBudgetExceeded()
        if self._last_request is not None:
            remaining = self.site.request_delay_sec - (self.clock() - self._last_request)
            if remaining > 0:
                self.sleep(remaining)
        self._last_request = self.clock()
        self.requests_made += 1

    def check_page(self, html: str, title: str) -> None:
        content = (html + "\n" + title).lower()
        for marker in (
            "captcha",
            "recaptcha",
            "자동입력 방지",
            "access denied",
            "too many requests",
            "403 forbidden",
        ):
            if marker in content:
                raise CrawlBlocked(marker)
