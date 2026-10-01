"""Safe converters for API-Football payloads.

The provider mixes types freely across endpoints (ints as strings, percentages as
"78%", null for missing, "-" for unavailable). These helpers normalize to Python
values or None — never 0 for missing data (no-fabrication rule).
"""

from __future__ import annotations

from datetime import UTC, date, datetime


def to_int(value: object | None) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value == int(value) else round(value)
    if isinstance(value, str):
        cleaned = value.strip()
        if not cleaned or cleaned in {"-", "null", "None", "N/A"}:
            return None
        try:
            return int(float(cleaned))
        except ValueError:
            return None
    return None


def to_float(value: object | None) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.strip().rstrip("%")
        if not cleaned or cleaned in {"-", "null", "None", "N/A"}:
            return None
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def to_str(value: object | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value.strip() or None
    return str(value)


def to_bool(value: object | None) -> bool | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    return None


def parse_datetime_utc(value: object | None) -> datetime | None:
    """Parse API-Football dates like 2026-09-14T18:30:00+00:00 (naive values treated as UTC)."""
    text = to_str(value)
    if not text:
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:

        parsed = parsed.replace(tzinfo=UTC)
    return parsed


def parse_date(value: object | None) -> date | None:
    text = to_str(value)
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None
