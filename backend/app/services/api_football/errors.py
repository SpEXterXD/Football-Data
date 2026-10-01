"""Errors raised by the API-Football transport layer."""

from __future__ import annotations


class ApiFootballError(RuntimeError):
    """Non-retryable failure reported by API-Football (auth, quota, bad params, ...)."""

    def __init__(self, message: str, *, errors: object | None = None, status_code: int | None = None):
        super().__init__(message)
        self.errors = errors
        self.status_code = status_code


class DemoEndpointNotSupported(LookupError):
    """Raised when the demo dataset is asked for an endpoint it cannot serve."""


class DataNotCoveredError(LookupError):
    """Raised when a competition's coverage does not include the requested feature."""
