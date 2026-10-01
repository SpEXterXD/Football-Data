"""Data-provider package: live API-Football client, demo client, cache, rate limit."""

from app.services.api_football.cache import ResponseCache
from app.services.api_football.client import ApiFootballClient, FootballDataProvider
from app.services.api_football.errors import (
    ApiFootballError,
    DataNotCoveredError,
    DemoEndpointNotSupported,
)
from app.services.api_football.rate_limit import MinIntervalLimiter

__all__ = [
    "ApiFootballClient",
    "ApiFootballError",
    "DataNotCoveredError",
    "DemoEndpointNotSupported",
    "FootballDataProvider",
    "MinIntervalLimiter",
    "ResponseCache",
]
