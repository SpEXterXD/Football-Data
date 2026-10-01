"""API-Football v3 transport: typed provider interface + live HTTP client.

- `FootballDataProvider` is the only thing ingestion services depend on; the demo
  client (and tests' fake client) implement the same interface.
- Caching (per-endpoint TTLs), rate limiting, and retry/backoff live here so
  callers never think about quota mechanics.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any

import httpx

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.services.api_football.cache import ResponseCache
from app.services.api_football.errors import ApiFootballError
from app.services.api_football.rate_limit import MinIntervalLimiter

logger = get_logger(__name__)

RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


def ttl_for_path(path: str, params: dict | None, settings: Settings) -> int:
    """Per-endpoint TTLs (docs/INGESTION.md §2). Sub-resource paths are matched first."""
    path = path.strip("/")
    params = params or {}
    if path == "fixtures" and params.get("live"):
        return settings.cache_ttl_fixtures_live
    if path.startswith("fixtures/"):
        sub = path.split("/", 1)[1]
        if sub == "events":
            return settings.cache_ttl_fixture_events
        if sub == "statistics":
            return settings.cache_ttl_fixture_statistics
        if sub == "players":
            return settings.cache_ttl_fixture_players
        if sub == "lineups":
            return settings.cache_ttl_fixture_lineups
    if path == "fixtures":
        return settings.cache_ttl_fixtures
    if path == "leagues":
        return settings.cache_ttl_leagues
    if path == "teams":
        return settings.cache_ttl_teams
    if path == "players":
        return settings.cache_ttl_players
    if path == "standings":
        return settings.cache_ttl_standings
    if path == "predictions":
        return settings.cache_ttl_predictions
    if path == "injuries":
        return settings.cache_ttl_injuries
    return settings.cache_default_ttl


class FootballDataProvider(ABC):
    """Semantic interface over API-Football GET endpoints; returns raw envelopes."""

    @abstractmethod
    def get(self, path: str, params: dict | None = None) -> dict[str, Any]: ...

    def get_leagues(self, **params: Any) -> dict[str, Any]:
        return self.get("leagues", params)

    def get_teams(self, **params: Any) -> dict[str, Any]:
        return self.get("teams", params)

    def get_players(self, **params: Any) -> dict[str, Any]:
        return self.get("players", params)

    def get_fixtures(self, **params: Any) -> dict[str, Any]:
        return self.get("fixtures", params)

    def get_fixture_events(self, fixture_id: int) -> dict[str, Any]:
        return self.get("fixtures/events", {"fixture": fixture_id})

    def get_fixture_lineups(self, fixture_id: int) -> dict[str, Any]:
        return self.get("fixtures/lineups", {"fixture": fixture_id})

    def get_fixture_statistics(self, fixture_id: int) -> dict[str, Any]:
        return self.get("fixtures/statistics", {"fixture": fixture_id})

    def get_fixture_players(self, fixture_id: int) -> dict[str, Any]:
        return self.get("fixtures/players", {"fixture": fixture_id})

    def get_standings(self, **params: Any) -> dict[str, Any]:
        return self.get("standings", params)

    def get_predictions(self, fixture_id: int) -> dict[str, Any]:
        return self.get("predictions", {"fixture": fixture_id})

    def get_injuries(self, **params: Any) -> dict[str, Any]:
        return self.get("injuries", params)

    def get_topscorers(self, **params: Any) -> dict[str, Any]:
        return self.get("topscorers", params)

    def get_topassists(self, **params: Any) -> dict[str, Any]:
        return self.get("topassists", params)

    def get_head_to_head(self, home_id: int, away_id: int, **params: Any) -> dict[str, Any]:
        return self.get("fixtures/headtohead", {"h2h": f"{home_id}-{away_id}", **params})


class ApiFootballClient(FootballDataProvider):
    """Live client. Retries 429/5xx/transport errors with backoff; caches GETs."""

    def __init__(
        self,
        settings: Settings | None = None,
        cache: ResponseCache | None = None,
        limiter: MinIntervalLimiter | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        if not self.settings.api_football_key:
            raise ApiFootballError("API_FOOTBALL_KEY is not configured (demo mode is the no-key path)")
        self.cache = cache or ResponseCache.from_settings(self.settings)
        self.limiter = limiter or MinIntervalLimiter.from_rpm(self.settings.api_football_rpm)
        self._http = http_client or httpx.Client(
            base_url=self.settings.api_football_base_url,
            timeout=self.settings.api_football_timeout_seconds,
            headers={"x-apisports-key": self.settings.api_football_key},
        )

    def get(self, path: str, params: dict | None = None) -> dict[str, Any]:
        clean_params = {k: v for k, v in (params or {}).items() if v is not None}
        key = self.cache.make_key(path, clean_params)
        if (cached := self.cache.get(key)) is not None:
            return cached
        payload = self._request(path, clean_params)
        self.cache.set(key, payload, ttl_for_path(path, clean_params, self.settings))
        return payload

    def get_fixtures_by_ids(self, fixture_ids: list[int]) -> list[dict[str, Any]]:
        """Batched retrieval via the `ids` parameter — never one request per fixture."""
        chunk_size = max(1, self.settings.api_football_fixture_batch_size)
        items: list[dict[str, Any]] = []
        ids = list(fixture_ids)
        for start in range(0, len(ids), chunk_size):
            chunk = ids[start : start + chunk_size]
            payload = self.get("fixtures", {"ids": "-".join(str(i) for i in chunk)})
            items.extend(payload.get("response", []))
        return items

    def _request(self, path: str, params: dict) -> dict[str, Any]:
        max_retries = self.settings.api_football_max_retries
        last_error: Exception | None = None
        for attempt in range(max_retries + 1):
            self.limiter.wait()
            try:
                response = self._http.get(f"/{path.strip('/')}", params=params)
            except httpx.TransportError as exc:
                last_error = exc
                logger.warning("Transport error on %s (attempt %d): %s", path, attempt + 1, exc)
                self._sleep_backoff(attempt)
                continue

            if response.status_code in RETRYABLE_STATUS_CODES:
                last_error = ApiFootballError(
                    f"HTTP {response.status_code} from /{path}", status_code=response.status_code
                )
                retry_after = response.headers.get("Retry-After")
                self._sleep_backoff(attempt, float(retry_after) if retry_after else None)
                continue

            if response.status_code >= 400:
                raise ApiFootballError(
                    f"HTTP {response.status_code} from /{path}: {response.text[:200]}",
                    status_code=response.status_code,
                )

            data = response.json()
            errors = data.get("errors")
            if errors:  # [] or {} means OK; anything else is a provider-reported failure
                raise ApiFootballError(f"API-Football error on /{path}: {errors}", errors=errors)
            return data

        raise last_error or ApiFootballError(f"Request to /{path} failed after retries")

    @staticmethod
    def _sleep_backoff(attempt: int, override_seconds: float | None = None) -> None:
        time.sleep(override_seconds if override_seconds is not None else min(2**attempt, 30))
