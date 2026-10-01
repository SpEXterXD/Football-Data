import fakeredis
import httpx
import pytest

from app.core.config import Settings
from app.services.api_football.cache import ResponseCache
from app.services.api_football.client import ApiFootballClient
from app.services.api_football.errors import ApiFootballError
from app.services.api_football.rate_limit import MinIntervalLimiter

ENVELOPE = {
    "get": "fixtures",
    "parameters": {},
    "errors": [],
    "results": 1,
    "paging": {"current": 1, "total": 1},
    "response": [{"fixture": {"id": 1}}],
}


def make_client(handler, settings: Settings | None = None, cache=None) -> tuple[ApiFootballClient, httpx.Client]:
    transport = httpx.MockTransport(handler)
    http_client = httpx.Client(transport=transport, base_url="https://api.test")
    resolved = settings or Settings(api_football_key="test-key", demo_mode=False, cache_disabled=True)
    client = ApiFootballClient(
        settings=resolved,
        cache=cache or ResponseCache("af:test", None),
        limiter=MinIntervalLimiter(0),
        http_client=http_client,
    )
    return client, http_client


def test_success_envelope_parsed():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(200, json=ENVELOPE)

    client, _ = make_client(handler)
    payload = client.get("fixtures", {"league": 42})
    assert payload["results"] == 1
    assert calls["n"] == 1


def test_retries_on_429_then_succeeds():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, json={"errors": ["rate limit"]}, headers={"Retry-After": "0"})
        return httpx.Response(200, json=ENVELOPE)

    client, _ = make_client(handler)
    payload = client.get("fixtures")
    assert payload["results"] == 1
    assert calls["n"] == 2


def test_error_envelope_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json={"get": "fixtures", "errors": {"token": "missing key"}, "results": 0, "response": []}
        )

    client, _ = make_client(handler)
    with pytest.raises(ApiFootballError):
        client.get("fixtures")


def test_http_error_raises():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"message": "forbidden"})

    client, _ = make_client(handler)
    with pytest.raises(ApiFootballError):
        client.get("fixtures")


def test_cache_prevents_second_http_call():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(200, json=ENVELOPE)

    cache = ResponseCache("af:test", fakeredis.FakeStrictRedis())
    client, _ = make_client(handler, cache=cache)
    client.get("fixtures", {"id": 1})
    client.get("fixtures", {"id": 1})
    assert calls["n"] == 1


def test_get_fixtures_by_ids_batches_requests():
    calls = {"paths": []}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["paths"].append(str(request.url.params.get("ids")))
        return httpx.Response(200, json=ENVELOPE)

    settings = Settings(
        api_football_key="test-key",
        demo_mode=False,
        cache_disabled=True,
        api_football_fixture_batch_size=2,
    )
    client, _ = make_client(handler, settings=settings)
    items = client.get_fixtures_by_ids([1, 2, 3])
    assert len(items) == 2  # canned envelope carries one fixture per call
    assert calls["paths"] == ["1-2", "3"]


def test_live_ttl_resolution():
    from app.services.api_football.client import ttl_for_path

    settings = Settings(api_football_key="k", demo_mode=False)
    assert ttl_for_path("fixtures", {"live": "all"}, settings) == settings.cache_ttl_fixtures_live
    assert ttl_for_path("fixtures/events", {"fixture": 1}, settings) == settings.cache_ttl_fixture_events
    assert ttl_for_path("standings", {}, settings) == settings.cache_ttl_standings
    assert ttl_for_path("unknown_endpoint", {}, settings) == settings.cache_default_ttl
