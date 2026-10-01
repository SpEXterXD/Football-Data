"""Player form computation (rolling rating windows, trend, recent match log)."""

from __future__ import annotations

from sqlalchemy.orm import Session, aliased

from app.db.models import Fixture, FixturePlayerStatistic, Team
from app.services.analytics.config import (
    FORM_WINDOWS,
    FORM_WINDOWS_VERSION,
    TREND_FALL_DELTA,
    TREND_MIN_MATCHES,
    TREND_SURGE_DELTA,
)


def _avg(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


class PlayerFormService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _match_log(self, player_id: int, league_id: int | None, season: int | None, limit: int = 10):
        home = aliased(Team)
        away = aliased(Team)
        query = (
            self.db.query(FixturePlayerStatistic, Fixture, home.name, away.name)
            .join(Fixture, FixturePlayerStatistic.fixture_id == Fixture.id)
            .outerjoin(home, Fixture.home_team_id == home.id)
            .outerjoin(away, Fixture.away_team_id == away.id)
            .filter(
                FixturePlayerStatistic.player_id == player_id,
                Fixture.status_short == "FT",
            )
            .order_by(Fixture.date_utc.desc())
        )
        if league_id is not None:
            query = query.filter(Fixture.league_id == league_id)
        if season is not None:
            query = query.filter(Fixture.season == season)
        return query.limit(limit).all()

    def form_summary(self, player_id: int, league_id: int | None = None, season: int | None = None) -> dict:
        rows = list(reversed(self._match_log(player_id, league_id, season)))  # oldest → newest
        ratings = [float(stat.rating) for stat, _f, _hn, _an in rows if stat.rating is not None]
        goals = sum(stat.goals or 0 for stat, _f, _hn, _an in rows)

        window_averages = {
            str(window): _avg(ratings[-window:]) if len(ratings) >= 1 else None
            for window in FORM_WINDOWS
        }
        season_avg = _avg(ratings)
        recent5 = ratings[-5:]

        trend = None
        if season_avg is not None and len(recent5) >= TREND_MIN_MATCHES:
            delta = round(_avg(recent5) - season_avg, 2)  # type: ignore[operator]
            if delta >= TREND_SURGE_DELTA:
                trend = "rising"
            elif delta <= TREND_FALL_DELTA:
                trend = "falling"
            else:
                trend = "stable"

        recent_matches = [
            {
                "fixture_id": fixture.id,
                "date_utc": fixture.date_utc.isoformat() if fixture.date_utc else None,
                "home_team_id": fixture.home_team_id,
                "away_team_id": fixture.away_team_id,
                "home_team_name": home_name,
                "away_team_name": away_name,
                "home_goals": fixture.home_goals,
                "away_goals": fixture.away_goals,
                "minutes": stat.minutes,
                "rating": float(stat.rating) if stat.rating is not None else None,
                "goals": stat.goals,
                "assists": stat.assists,
                "is_substitute": stat.is_substitute,
            }
            for stat, fixture, home_name, away_name in rows
        ]

        return {
            "version": FORM_WINDOWS_VERSION,
            "windows": window_averages,
            "season_avg_rating": season_avg,
            "trend": trend,
            "matches_available": len(rows),
            "goals_in_log": goals if rows else None,
            "recent_matches": recent_matches,
        }
