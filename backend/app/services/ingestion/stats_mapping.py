"""Shared mapper for API-Football player statistics blocks.

Used by both the fixture player-stats sync (`fixtures/players`) and the season
player sync (`players`) — the statistics block shape is identical.
"""

from __future__ import annotations

from typing import Any

from app.services.api_football.parsing import to_float, to_int, to_str


def _int(block: dict | None, *path: str) -> int | None:
    node: Any = block
    for key in path:
        if not isinstance(node, dict):
            return None
        node = node.get(key)
    return to_int(node)


def map_player_statistics(stats: dict) -> dict:
    """Flatten one API `statistics[]` entry into model-column values (superset)."""
    games = stats.get("games") or {}
    passes = stats.get("passes") or {}
    return {
        "appearances": _int(games, "appearences"),
        "lineups": _int(games, "lineups"),
        "minutes": _int(games, "minutes"),
        "position": to_str(games.get("position")),
        "rating": to_float(games.get("rating")),
        "is_captain": True if games.get("captain") else False,
        "is_substitute": True if games.get("substitute") else False,
        "substitutes_in": _int(stats.get("substitutes") or {}, "in"),
        "substitutes_out": _int(stats.get("substitutes") or {}, "out"),
        "shots_total": _int(stats.get("shots") or {}, "total"),
        "shots_on": _int(stats.get("shots") or {}, "on"),
        "goals": _int(stats.get("goals") or {}, "total"),
        "conceded": _int(stats.get("goals") or {}, "conceded"),
        "assists": _int(stats.get("goals") or {}, "assists"),
        "saves": _int(stats.get("goals") or {}, "saves"),
        "passes_total": _int(passes, "total"),
        "passes_key": _int(passes, "key"),
        "passes_accuracy": _int(passes, "accuracy"),
        "tackles_total": _int(stats.get("tackles") or {}, "total"),
        "tackles_blocks": _int(stats.get("tackles") or {}, "blocks"),
        "tackles_interceptions": _int(stats.get("tackles") or {}, "interceptions"),
        "duels_total": _int(stats.get("duels") or {}, "total"),
        "duels_won": _int(stats.get("duels") or {}, "won"),
        "dribbles_attempts": _int(stats.get("dribbles") or {}, "attempts"),
        "dribbles_success": _int(stats.get("dribbles") or {}, "success"),
        "fouls_drawn": _int(stats.get("fouls") or {}, "drawn"),
        "fouls_committed": _int(stats.get("fouls") or {}, "committed"),
        "cards_yellow": _int(stats.get("cards") or {}, "yellow"),
        "cards_yellowred": _int(stats.get("cards") or {}, "yellowred"),
        "cards_red": _int(stats.get("cards") or {}, "red"),
        "penalty_won": _int(stats.get("penalty") or {}, "won"),
        "penalty_committed": _int(stats.get("penalty") or {}, "commited"),  # provider's spelling
        "penalty_scored": _int(stats.get("penalty") or {}, "scored"),
        "penalty_missed": _int(stats.get("penalty") or {}, "missed"),
        "penalty_saved": _int(stats.get("penalty") or {}, "saved"),
    }


# Keys that exist only on the season aggregate model.
SEASON_ONLY_FIELDS = {"appearances", "lineups", "substitutes_in", "substitutes_out"}


def fixture_statistics_fields(stats: dict) -> dict:
    """Flattened values for `fixture_player_statistics` (drops season-only keys)."""
    return {k: v for k, v in map_player_statistics(stats).items() if k not in SEASON_ONLY_FIELDS}


def season_statistics_fields(stats: dict) -> dict:
    """Flattened values for `player_season_statistics` (drops fixture-only keys)."""
    return {k: v for k, v in map_player_statistics(stats).items() if k != "is_substitute"}
