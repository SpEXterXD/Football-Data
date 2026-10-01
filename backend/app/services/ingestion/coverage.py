"""Coverage-aware ingestion guards (docs/INGESTION.md §3).

API-Football publishes per-league/per-season `coverage`. Optional sub-resources
(events, lineups, statistics, player stats, standings, predictions) are only
requested when coverage explicitly allows them; otherwise the sync skips
gracefully and records the skip in `sync_runs.stats`.
"""

from __future__ import annotations

from typing import Any

# feature name -> path inside the coverage object
COVERAGE_PATHS: dict[str, tuple[str, ...]] = {
    "events": ("fixtures", "events"),
    "lineups": ("fixtures", "lineups"),
    "statistics_fixtures": ("fixtures", "statistics_fixtures"),
    "statistics_players": ("fixtures", "statistics_players"),
    "players": ("players",),
    "standings": ("standings",),
    "predictions": ("predictions",),
    "top_scorers": ("top_scorers",),
    "top_assists": ("top_assists",),
    "injuries": ("injuries",),
}

LIVE_STATUSES = {"1H", "HT", "2H", "ET", "BT", "P", "LIVE"}
TERMINAL_STATUSES = {"FT", "AET", "PEN", "PST", "CANC", "ABD", "AWD", "WO"}


def coverage_allows(coverage: dict[str, Any] | None, feature: str) -> bool:
    """True unless coverage explicitly says False. Unknown coverage is optimistic."""
    if coverage is None or feature not in COVERAGE_PATHS:
        return True
    node: Any = coverage
    for key in COVERAGE_PATHS[feature]:
        if not isinstance(node, dict) or key not in node:
            return True  # undocumented — attempt rather than silently starve the UI
        node = node[key]
    return bool(node)


def is_live_status(status_short: str | None) -> bool:
    return status_short in LIVE_STATUSES
