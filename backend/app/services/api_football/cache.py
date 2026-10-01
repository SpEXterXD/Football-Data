"""Redis-backed response cache with graceful degradation.

If Redis is unreachable the cache degrades to a no-op (logged once) so demo mode
and first-run local development never hard-require Redis.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)


class ResponseCache:
    def __init__(self, namespace: str, redis_client: Any | None) -> None:
        self.namespace = namespace
        self._redis = redis_client
        self._warned_unavailable = False

    @classmethod
    def from_settings(cls, settings) -> ResponseCache:
        if settings.cache_disabled:
            logger.info("Cache disabled by configuration (CACHE_DISABLED=true)")
            return cls(settings.cache_namespace, None)
        try:
            import redis

            client = redis.Redis.from_url(
                settings.redis_url, decode_responses=True, socket_connect_timeout=2
            )
            client.ping()
            logger.info("Redis cache connected at %s", settings.redis_url)
            return cls(settings.cache_namespace, client)
        except Exception as exc:  # pragma: no cover - depends on infra
            logger.warning("Redis unavailable (%s) — running with cache disabled", exc)
            return cls(settings.cache_namespace, None)

    def make_key(self, endpoint: str, params: dict | None) -> str:
        canonical = json.dumps(params or {}, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha1(canonical.encode("utf-8")).hexdigest()
        return f"{self.namespace}:{endpoint}:{digest}"

    def get(self, key: str) -> dict | None:
        if self._redis is None:
            return None
        try:
            raw = self._redis.get(key)
        except Exception as exc:
            self._warn(f"get failed: {exc}")
            return None
        if raw is None:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            logger.warning("Corrupt cache entry for %s — ignoring", key)
            return None

    def set(self, key: str, payload: dict, ttl_seconds: int) -> None:
        if self._redis is None:
            return
        try:
            self._redis.set(key, json.dumps(payload, separators=(",", ":")), ex=max(1, ttl_seconds))
        except Exception as exc:
            self._warn(f"set failed: {exc}")

    def ping(self) -> bool:
        if self._redis is None:
            return False
        try:
            return bool(self._redis.ping())
        except Exception:
            return False

    def _warn(self, message: str) -> None:
        if not self._warned_unavailable:
            logger.warning("Redis cache error (%s) — continuing uncached", message)
            self._warned_unavailable = True
