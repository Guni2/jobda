import logging

import httpx
import pytest
from pydantic import SecretStr


def adapter():
    from jobda.crawl import saramin_api

    return saramin_api


@pytest.mark.parametrize(
    "code,name",
    [
        (1, "ApiKeyMissing"),
        (2, "ApiKeyInvalid"),
        (3, "SaraminApiError"),
        (4, "ApiQuotaExceeded"),
        (99, "SaraminApiError"),
    ],
)
def test_error_mapping(code, name):
    api = adapter()
    transport = httpx.MockTransport(
        lambda req: httpx.Response(200, json={"code": code, "message": "private"})
    )
    client = api.SaraminApiClient(SecretStr("test-only"), transport=transport)
    with pytest.raises(getattr(api, name)) as error:
        client.fetch_page(0, 100)
    assert "private" not in str(error.value)


def test_missing_key_never_requests():
    api = adapter()
    transport = httpx.MockTransport(lambda req: pytest.fail("must not request"))
    with pytest.raises(api.ApiKeyMissing):
        api.SaraminApiClient(None, transport=transport).fetch_page(0, 100)


def test_request_and_no_secret_logs(caplog):
    api = adapter()
    seen = []

    def handle(req):
        seen.append(req)
        return httpx.Response(200, json={"jobs": {"job": [{"id": "1"}]}})

    caplog.set_level(logging.DEBUG)
    client = api.SaraminApiClient(SecretStr("test-only"), transport=httpx.MockTransport(handle))
    assert client.fetch_page(2, 100) == [{"id": "1"}]
    req = seen[0]
    assert req.headers["accept"] == "application/json"
    assert dict(req.url.params) == {
        "access-key": "test-only",
        "job_mid_cd": "2",
        "start": "2",
        "count": "100",
        "sort": "pd",
        "fields": "posting-date,expiration-date,keyword-code",
    }
    assert "test-only" not in caplog.text


def test_network_retries_are_bounded_and_sanitized(monkeypatch):
    api = adapter()
    calls, sleeps = [], []
    monkeypatch.setattr(api.time, "sleep", sleeps.append)

    def handle(req):
        calls.append(1)
        raise httpx.ConnectError(str(req.url), request=req)

    client = api.SaraminApiClient(SecretStr("test-only"), transport=httpx.MockTransport(handle))
    with pytest.raises(api.SaraminApiError) as error:
        client.fetch_page(0, 100)
    assert len(calls) == 3
    assert sleeps == [1, 2]
    assert "test-only" not in str(error.value)
    assert error.value.__cause__ is None


@pytest.mark.parametrize("payload", [None, {"jobs": None}, {"jobs": {"job": None}}])
def test_invalid_response_sanitized(payload):
    api = adapter()
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=payload))
    with pytest.raises(api.SaraminApiError):
        api.SaraminApiClient(SecretStr("test-only"), transport=transport).fetch_page(0, 100)


def test_request_delay_between_pages(monkeypatch):
    api = adapter()
    sleeps = []
    monkeypatch.setattr(api.time, "sleep", sleeps.append)
    monkeypatch.setattr(api.time, "monotonic", lambda: 10)
    client = api.SaraminApiClient(
        SecretStr("test-only"),
        request_delay_sec=3,
        transport=httpx.MockTransport(lambda req: httpx.Response(200, json={"jobs": {"job": []}})),
    )
    client.fetch_page(0, 100)
    client.fetch_page(1, 100)
    assert sleeps == [3]
