"""Explainable composite player rating (spec §6, player-score-v1).

Every score returns `{overall, components{...}, weights_version}`. Components
are computed from stored season statistics (per-90 where minutes allow) and the
recent match log; nothing is invented. A component with missing inputs is
`None` and excluded from the weighted mean, and the UI renders it as N/A.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.models import Player, PlayerSeasonStatistic
from app.services.analytics.config import (
    MATCHES_FOR_FULL_CONFIDENCE,
    MIN_RATED_MATCHES,
    NEUTRAL_SCORE,
    PLAYER_BENCHMARKS_PER_90,
    PLAYER_COMPONENT_WEIGHTS,
    PLAYER_SCORE_VERSION,
    POSITION_PROFILES,
    RATING_BENCHMARK,
    SMALL_SAMPLE_MINUTES,
)
from app.services.analytics.player_form import PlayerFormService

# Provider position → profile key. API-Football uses one-letter codes in
# players statistics ("G"/"D"/"M"/"F"); the long forms are accepted too.
PROVIDER_POSITION_PROFILE = {
    "G": "GK",
    "Goalkeeper": "GK",
    "D": "CB",
    "Defender": "CB",
    "M": "CM",
    "Midfielder": "CM",
    "F": "ST",
    "Attacker": "ST",
}


def _scale(rate: float | None, benchmark: float) -> float | None:
    """Map a rate to 0-100 where the benchmark value scores 70 (linear, capped)."""
    if rate is None or benchmark <= 0:
        return None
    return round(min(100.0, 70.0 * rate / benchmark), 1)


def _per90(total: int | float | None, minutes: float | None) -> float | None:
    if total is None or not minutes:
        return None
    return round(90.0 * float(total) / minutes, 3)


class PlayerRatingService:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------- components

    def _metric_components(self, stats: PlayerSeasonStatistic, minutes: float | None, profile_key: str) -> dict:
        """The five season-statistic components; goalkeeping metrics for GKs, else outfield."""
        if profile_key == "GK":
            saves_rate = _per90(stats.saves, minutes)
            return {
                "attack": {"score": None, "inputs": {}},
                "chance_creation": {"score": None, "inputs": {}},
                "finishing": {"score": None, "inputs": {}},
                "progression": {"score": None, "inputs": {}},
                "defense": {
                    "score": _scale(saves_rate, PLAYER_BENCHMARKS_PER_90["saves"]),
                    "inputs": {"saves_per_90": saves_rate},
                },
            }

        goal_contrib = _per90((stats.goals or 0) + (stats.assists or 0), minutes)
        key_passes = _per90(stats.passes_key, minutes)
        shots_on = _per90(stats.shots_on, minutes)

        conversion = None
        if stats.shots_on and stats.goals is not None:
            conversion = stats.goals / stats.shots_on
        finishing = None
        if conversion is not None and shots_on is not None:
            volume_score = _scale(shots_on, PLAYER_BENCHMARKS_PER_90["shots_on_target"]) or 0.0
            conversion_score = min(100.0, 70.0 * conversion / 0.5)
            finishing = round(0.4 * volume_score + 0.6 * conversion_score, 1)

        dribbles = _per90(stats.dribbles_success, minutes)
        fouls_drawn = _per90(stats.fouls_drawn, minutes)
        progression = None
        if stats.dribbles_success is not None or stats.fouls_drawn is not None:
            combined = (dribbles or 0.0) + (fouls_drawn or 0.0)
            progression = _scale(combined, PLAYER_BENCHMARKS_PER_90["progression_actions"])

        tackles_int = None
        if stats.tackles_total is not None or stats.tackles_interceptions is not None:
            tackles_int = _per90((stats.tackles_total or 0) + (stats.tackles_interceptions or 0), minutes)

        return {
            "attack": {
                "score": _scale(goal_contrib, PLAYER_BENCHMARKS_PER_90["goal_contributions"]),
                "inputs": {"goal_contributions_per_90": goal_contrib},
            },
            "chance_creation": {
                "score": _scale(key_passes, PLAYER_BENCHMARKS_PER_90["key_passes"]),
                "inputs": {"key_passes_per_90": key_passes},
            },
            "finishing": {
                "score": finishing,
                "inputs": {
                    "goals_per_shot_on_target": round(conversion, 3) if conversion is not None else None,
                    "shots_on_target_per_90": shots_on,
                },
            },
            "progression": {
                "score": progression,
                "inputs": {"dribbles_success_per_90": dribbles, "fouls_drawn_per_90": fouls_drawn},
            },
            "defense": {
                "score": _scale(tackles_int, PLAYER_BENCHMARKS_PER_90["defensive_actions"]),
                "inputs": {"tackles_interceptions_per_90": tackles_int},
            },
        }

    def _league_max_appearances(self, league_id: int | None, season: int | None) -> int | None:
        """Most appearances by any peer in the same league-season; the availability
        denominator tracks how far the season has actually progressed."""
        from sqlalchemy import func

        query = self.db.query(func.max(PlayerSeasonStatistic.appearances))
        if league_id is not None:
            query = query.filter(PlayerSeasonStatistic.league_id == league_id)
        if season is not None:
            query = query.filter(PlayerSeasonStatistic.season == season)
        return query.scalar()

    def rating(self, player_id: int, league_id: int | None = None, season: int | None = None) -> dict:
        player = self.db.get(Player, player_id)
        if player is None:
            raise LookupError(f"Player {player_id} not found")

        stats_query = self.db.query(PlayerSeasonStatistic).filter(
            PlayerSeasonStatistic.player_id == player_id
        )
        if season is not None:
            stats_query = stats_query.filter(PlayerSeasonStatistic.season == season)
        if league_id is not None:
            stats_query = stats_query.filter(PlayerSeasonStatistic.league_id == league_id)
        stats = stats_query.order_by(PlayerSeasonStatistic.season.desc()).first()
        if stats is None:
            return {
                "version": PLAYER_SCORE_VERSION,
                "overall": None,
                "components": {},
                "weights_version": PLAYER_SCORE_VERSION,
                "position_profile": None,
                "confidence": None,
                "sample": None,
                "note": "No stored season statistics for this player yet.",
            }

        minutes = float(stats.minutes) if stats.minutes else None
        profile_key = PROVIDER_POSITION_PROFILE.get(stats.position or "", "CM")
        weights = {**PLAYER_COMPONENT_WEIGHTS, **POSITION_PROFILES.get(profile_key, {})}

        components = self._metric_components(stats, minutes, profile_key)

        # consistency: availability (relative to the busiest peer) + season rating level
        league_max_apps = self._league_max_appearances(league_id or stats.league_id, season or stats.season)
        availability = (
            min(100.0, 70.0 * stats.appearances / league_max_apps)
            if stats.appearances and league_max_apps
            else None
        )
        rating_score = _scale(float(stats.rating) if stats.rating is not None else None, RATING_BENCHMARK)
        consistency_parts = [p for p in (availability, rating_score) if p is not None]
        components["consistency"] = {
            "score": round(sum(consistency_parts) / len(consistency_parts), 1) if consistency_parts else None,
            "inputs": {
                "appearances": stats.appearances,
                "season_avg_rating": float(stats.rating) if stats.rating is not None else None,
            },
        }

        # recent form: rated matches from the match log
        form = PlayerFormService(self.db).form_summary(player_id, league_id=league_id, season=season)
        rated = [m["rating"] for m in form["recent_matches"] if m["rating"] is not None]
        recent_avg = round(sum(rated) / len(rated), 2) if rated else None
        components["recent_form"] = {
            "score": _scale(recent_avg, RATING_BENCHMARK) if len(rated) >= MIN_RATED_MATCHES else None,
            "inputs": {"rated_matches": len(rated), "recent_avg_rating": recent_avg},
        }

        # weighted mean over available components (weights renormalized)
        available = {key: detail["score"] for key, detail in components.items() if detail["score"] is not None}
        total_weight = sum(w for key, w in weights.items() if key in available)
        overall = (
            round(sum(weights[key] * score for key, score in available.items()) / total_weight, 1)
            if total_weight > 0
            else None
        )
        for key, detail in components.items():
            detail["weight"] = weights.get(key, 0.0)

        appearances = stats.appearances or 0
        confidence = "low"
        if overall is not None:
            if appearances >= MATCHES_FOR_FULL_CONFIDENCE and (minutes or 0) >= SMALL_SAMPLE_MINUTES:
                confidence = "high"
            elif appearances >= 3:
                confidence = "medium"
            if (minutes or 0) < SMALL_SAMPLE_MINUTES:
                overall = round(0.5 * overall + 0.5 * NEUTRAL_SCORE, 1)
                confidence = "low"

        return {
            "version": PLAYER_SCORE_VERSION,
            "overall": overall,
            "components": components,
            "weights_version": PLAYER_SCORE_VERSION,
            "position_profile": profile_key,
            "confidence": confidence,
            "sample": {
                "minutes": stats.minutes,
                "appearances": stats.appearances,
                "rated_matches": len(rated),
            },
        }
