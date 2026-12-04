"""Official Saramin job-search API only; never follows posting/detail URLs."""

import logging
import re
import time
from typing import Any, Protocol

import httpx
from pydantic import SecretStr


class SaraminApiError(Exception):
    pass


class ApiKeyMissing(SaraminApiError):
    pass


class ApiKeyInvalid(SaraminApiError):
    pass


class ApiQuotaExceeded(SaraminApiError):
    pass


class _RedactAccessKey(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = re.sub(r'(access-key=)[^&\s"\']+', r"\1[REDACTED]", record.getMessage())
        record.args = ()
        return True


# httpx logs request URLs at INFO, including query parameters.
logging.getLogger("httpx").addFilter(_RedactAccessKey())


class JobSearchClient(Protocol):
    def fetch_page(self, start: int, count: int) -> list[dict[str, Any]]: ...


class SaraminApiClient:
    def __init__(
        self,
        key: SecretStr | None,
        base_url: str = "https://oapi.saramin.co.kr",
        *,
        transport: httpx.BaseTransport | None = None,
        request_delay_sec: float = 0,
        search_params: dict[str, str] | None = None,
    ) -> None:
        self._key = key
        self._base_url = base_url.rstrip("/")
        self._transport = transport
        self._delay = request_delay_sec
        self._search_params = search_params if search_params is not None else {"job_mid_cd": "2"}
        self._last_request: float | None = None

    def fetch_page(self, start: int, count: int) -> list[dict[str, Any]]:
        if self._key is None or not self._key.get_secret_value().strip():
            raise ApiKeyMissing("SARAMIN_API_KEY is required")
        params: dict[str, str | int] = {
            "sort": "pd",
            **self._search_params,
            "access-key": self._key.get_secret_value(),
            "start": start,
            "count": count,
            "fields": "posting-date,expiration-date,keyword-code",
        }
        payload: Any = None
        failed = False
        with httpx.Client(transport=self._transport, timeout=30, follow_redirects=False) as client:
            for attempt in range(3):
                if self._last_request is not None and self._delay > 0:
                    time.sleep(max(0, self._delay - (time.monotonic() - self._last_request)))
                self._last_request = time.monotonic()
                try:
                    response = client.get(
                        self._base_url + "/job-search", params=params, headers={"Accept": "application/json"}
                    )
                    response.raise_for_status()
                    payload = response.json()
                    break
                except httpx.TransportError:
                    if attempt == 2:
                        failed = True
                        break
                    time.sleep(2**attempt)
                except (httpx.HTTPStatusError, ValueError):
                    failed = True
                    break
        # Raise outside exception handlers: neither cause nor context retains a secret URL.
        if failed:
            raise SaraminApiError("Saramin API request failed")
        if not isinstance(payload, dict):
            raise SaraminApiError("Invalid Saramin API response")
        if "code" in payload:
            errors = {"1": ApiKeyMissing, "2": ApiKeyInvalid, "4": ApiQuotaExceeded}
            raise errors.get(str(payload["code"]), SaraminApiError)("Saramin API rejected request")
        container = payload.get("jobs", {})
        if not isinstance(container, dict):
            raise SaraminApiError("Invalid Saramin API response")
        jobs = container.get("job", [])
        if not isinstance(jobs, list) or not all(isinstance(job, dict) for job in jobs):
            raise SaraminApiError("Invalid Saramin job list")
        return jobs


class FakeSaraminClient:
    def __init__(self, pages: list[list[dict[str, Any]]]) -> None:
        self.pages = pages

    def fetch_page(self, start: int, count: int) -> list[dict[str, Any]]:
        return self.pages[start][:count] if start < len(self.pages) else []
