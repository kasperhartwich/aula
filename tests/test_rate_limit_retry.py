"""Tests for the wait-and-retry on HTTP 429 in AulaApiClient."""

import pytest

from aula.api_client import AulaApiClient
from tests.fakes import FakeHttpClient, http_status, ok

URL = "https://www.aula.dk/api/v23?method=test.method"


@pytest.fixture
def sleeps(monkeypatch):
    recorded: list[float] = []

    async def fake_sleep(delay):
        recorded.append(delay)

    monkeypatch.setattr("aula.api_client.asyncio.sleep", fake_sleep)
    return recorded


def _client(*answers):
    http = FakeHttpClient()
    http.aula("test.method", *answers)
    return http, AulaApiClient(http)


@pytest.mark.asyncio
async def test_429_waits_and_retries(sleeps):
    http, client = _client(http_status(429), ok({"ok": True}))
    resp = await client._request_with_version_retry("get", URL)
    assert resp.status_code == 200
    assert sleeps == [3.0]
    assert len(http.calls("test.method")) == 2


@pytest.mark.asyncio
async def test_429_gives_up_and_returns_the_429(sleeps):
    http, client = _client(http_status(429), http_status(429))
    resp = await client._request_with_version_retry("get", URL)
    assert resp.status_code == 429
    assert len(http.calls("test.method")) == 2


@pytest.mark.asyncio
async def test_429_honours_a_small_retry_after(sleeps):
    _, client = _client(http_status(429, headers={"retry-after": "2"}), ok({"ok": True}))
    resp = await client._request_with_version_retry("get", URL)
    assert resp.status_code == 200
    assert sleeps == [2.0]


@pytest.mark.asyncio
async def test_429_with_a_long_retry_after_is_not_retried(sleeps):
    http, client = _client(http_status(429, headers={"retry-after": "3600"}))
    resp = await client._request_with_version_retry("get", URL)
    assert resp.status_code == 429
    assert len(http.calls("test.method")) == 1
    assert sleeps == []


@pytest.mark.asyncio
async def test_429_with_an_http_date_retry_after_is_not_retried(sleeps):
    http, client = _client(
        http_status(429, headers={"retry-after": "Fri, 13 Nov 2026 12:00:00 GMT"})
    )
    resp = await client._request_with_version_retry("get", URL)
    assert resp.status_code == 429
    assert len(http.calls("test.method")) == 1
    assert sleeps == []
