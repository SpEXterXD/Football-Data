"""Global minimum-interval rate limiter for the shared API-Football quota."""

from __future__ import annotations

import threading
import time


class MinIntervalLimiter:
    """Serializes callers so consecutive requests are at least `interval_seconds` apart.

    Sleeping happens while holding the lock: concurrent workers intentionally queue
    behind the single shared budget rather than bursting past the provider limit.
    """

    def __init__(self, interval_seconds: float) -> None:
        self.interval_seconds = max(0.0, interval_seconds)
        self._lock = threading.Lock()
        self._next_allowed = 0.0

    @classmethod
    def from_rpm(cls, requests_per_minute: int) -> MinIntervalLimiter:
        if requests_per_minute <= 0:
            return cls(0.0)
        return cls(60.0 / requests_per_minute)

    def wait(self) -> None:
        if self.interval_seconds <= 0:
            return
        with self._lock:
            now = time.monotonic()
            delay = self._next_allowed - now
            if delay > 0:
                time.sleep(delay)
                self._next_allowed += self.interval_seconds
            else:
                self._next_allowed = now + self.interval_seconds
