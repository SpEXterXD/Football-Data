import fakeredis

from app.services.api_football.cache import ResponseCache


def make_cache():
    return ResponseCache("af:test", fakeredis.FakeStrictRedis())


def test_roundtrip_and_key_stability():
    cache = make_cache()
    key = cache.make_key("fixtures", {"league": 42, "season": 2025})
    assert key == cache.make_key("fixtures", {"season": 2025, "league": 42})
    cache.set(key, {"results": 1}, ttl_seconds=60)
    assert cache.get(key) == {"results": 1}


def test_missing_key_returns_none():
    cache = make_cache()
    assert cache.get(cache.make_key("fixtures", {"id": 1})) is None


def test_corrupt_payload_is_ignored():
    cache = make_cache()
    key = cache.make_key("leagues", {})
    cache._redis.set(key, "not json")
    assert cache.get(key) is None


def test_unavailable_redis_degrades_to_noop():
    cache = ResponseCache("af:test", None)
    cache.set("k", {"a": 1}, 10)
    assert cache.get("k") is None
    assert cache.ping() is False


def test_ping():
    assert make_cache().ping() is True
