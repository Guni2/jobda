import time
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

from jobda.crawl.robots import normalize_robots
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
    asset_domains: tuple[str, ...] = ()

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
            tuple(site.asset_domains or []),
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
        robots_loader: Callable[[str], str] | None = None,
        robots_cache: Callable[[str], str | None] | None = None,
    ):
        self.site = site
        self.clock = clock
        self.sleep = sleep
        self.requests_made = 0
        self._last_request: float | None = None
        self._robots: RobotFileParser | None = None
        self.robots_loader = robots_loader
        self.robots_cache = robots_cache
        self._robots_by_origin: dict[str, RobotFileParser] = {}
        if robots_txt is not None:
            self._robots = RobotFileParser()
            self._robots.parse(normalize_robots(robots_txt).splitlines())
            self._robots_by_origin[f"https://{site.base_domain}"] = self._robots

    def validate_url(self, url: str, *, asset: bool = False) -> None:
        parsed = urlsplit(url)
        hosts = (self.site.base_domain, *self.site.asset_domains) if asset else (self.site.base_domain,)
        if (parsed.scheme not in ("http", "https") or parsed.hostname not in hosts
                or parsed.username or parsed.port not in (None, 80, 443)):
            raise DomainNotAllowed(url)

    def before_request(self, url: str, *, asset: bool = False) -> None:
        self.validate_url(url, asset=asset)
        parsed = urlsplit(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        robots = self._robots_by_origin.get(origin)
        if robots is None and self.robots_loader is not None:
            robots_url = origin + "/robots.txt"
            text = self.robots_cache(robots_url) if self.robots_cache else None
            if text is None:
                # Only an actual robots network request consumes a slot and delay.
                self._reserve_request()
                text = self.robots_loader(robots_url)
            robots = RobotFileParser()
            robots.parse(normalize_robots(text).splitlines())
            self._robots_by_origin[origin] = robots
            if parsed.hostname == self.site.base_domain:
                self._robots = robots
        if robots is not None and not robots.can_fetch("*", url):
            raise RobotsDisallowed(url)
        self._reserve_request()

    def _reserve_request(self) -> None:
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
