"""Provider selection: demo client (static data, zero network) vs live API-Football client."""

from __future__ import annotations

from app.core.config import Settings, get_settings
from app.services.api_football.client import ApiFootballClient, FootballDataProvider
from app.services.api_football.demo_client import DemoApiClient


def make_provider(settings: Settings | None = None) -> FootballDataProvider:
    resolved = settings or get_settings()
    if resolved.demo_mode:
        return DemoApiClient(resolved.demo_data_dir)
    return ApiFootballClient(resolved)
