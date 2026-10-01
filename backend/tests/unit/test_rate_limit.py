import time

from app.services.api_football.rate_limit import MinIntervalLimiter


def test_limiter_enforces_min_interval():
    limiter = MinIntervalLimiter(0.05)
    start = time.monotonic()
    limiter.wait()
    limiter.wait()
    elapsed = time.monotonic() - start
    assert elapsed >= 0.045, f"second call must wait for the interval, took {elapsed:.3f}s"


def test_limiter_zero_interval_is_pass_through():
    limiter = MinIntervalLimiter(0)
    start = time.monotonic()
    for _ in range(5):
        limiter.wait()
    assert time.monotonic() - start < 0.1


def test_from_rpm():
    assert MinIntervalLimiter.from_rpm(10).interval_seconds == 6.0
    assert MinIntervalLimiter.from_rpm(0).interval_seconds == 0
    assert MinIntervalLimiter.from_rpm(60).interval_seconds == 1.0
