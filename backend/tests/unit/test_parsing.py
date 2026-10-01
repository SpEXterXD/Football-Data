from datetime import UTC, date, datetime

from app.services.api_football.parsing import (
    parse_date,
    parse_datetime_utc,
    to_bool,
    to_float,
    to_int,
    to_str,
)


def test_to_int_handles_provider_variants():
    assert to_int("12") == 12
    assert to_int(7) == 7
    assert to_int("0") == 0  # real zero is preserved
    assert to_int("-") is None
    assert to_int("") is None
    assert to_int(None) is None
    assert to_int("7.0") == 7


def test_to_float_handles_percent_and_rating():
    assert to_float("78%") == 78.0
    assert to_float("7.3") == 7.3
    assert to_float(None) is None
    assert to_float("-") is None
    assert to_float(0) == 0.0


def test_to_str_and_bool():
    assert to_str(" x ") == "x"
    assert to_str("") is None
    assert to_bool(True) is True
    assert to_bool(None) is None
    assert to_bool("true") is None  # provider booleans are real booleans


def test_datetime_parsing():
    assert parse_datetime_utc("2025-08-10T14:00:00+00:00") == datetime(
        2025, 8, 10, 14, 0, tzinfo=UTC
    )
    assert parse_datetime_utc("2025-08-10T14:00:00Z").tzinfo is not None
    assert parse_datetime_utc("2025-08-10T14:00:00") == datetime(
        2025, 8, 10, 14, 0, tzinfo=UTC
    )  # naive treated as UTC
    assert parse_datetime_utc("garbage") is None
    assert parse_datetime_utc(None) is None


def test_date_parsing():
    assert parse_date("2025-08-10") == date(2025, 8, 10)
    assert parse_date("2025-08-10T14:00:00+00:00") == date(2025, 8, 10)
    assert parse_date(None) is None
