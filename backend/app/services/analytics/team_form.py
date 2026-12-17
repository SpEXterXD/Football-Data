"""Team form computation (rolling results, PPG splits). Services only (no inline math in routes)."""

from __future__ import annotations

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db.models import Fixture, TeamSeasonStatistic
from app.services.analytics.config import FORM_WINDOWS_VERSION, TRENDING_WINDOW


class TeamFormService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _finished_fixtures(self, team_id: int, league_id: int | None, season: int | None, limit: int):
        query = (
            self.db.query(Fixture)
            .filter(
                or_(Fixture.home_team_id == team_id, Fixture.away_team_id == team_id),
                Fixture.status_short == "FT",
            )
            .order_by(Fixture.date_utc.desc())
        )
        if league_id is not None:
            query = query.filter(Fixture.league_id == league_id)
        if season is not None:
            query = query.filter(Fixture.season == season)
        return query.limit(limit).all()

    def _result(self, fixture: Fixture, team_id: int) -> tuple[str, int, int]:
        """(W/D/L, goals_for, goals_against) for the team in this finished fixture."""
        is_home = fixture.home_team_id == team_id
        gf = fixture.home_goals if is_home else fixture.away_goals
        ga = fixture.away_goals if is_home else fixture.home_goals
        gf, ga = gf or 0, ga or 0
        return ("W" if gf > ga else "L" if gf < ga else "D"), gf, ga

    def form_summary(self, team_id: int, league_id: int | None = None, season: int | None = None) -> dict:
        recent = self._finished_fixtures(team_id, league_id, season, limit=TRENDING_WINDOW)
        results = [self._result(f, team_id) for f in reversed(recent)]  # oldest → newest
        form_string = "".join(r[0] for r in results)
        points = sum(3 if r[0] == "W" else 1 if r[0] == "D" else 0 for r in results)
        last5 = {
            "form": form_string,
            "played": len(results),
            "ppg": round(points / len(results), 2) if results else None,
            "goals_for": sum(r[1] for r in results) if results else None,
            "goals_against": sum(r[2] for r in results) if results else None,
            "fixtures": [f.id for f in reversed(recent)],
        }

        season_row = None
        if league_id is not None and season is not None:
            season_row = (
                self.db.query(TeamSeasonStatistic)
                .filter(
                    TeamSeasonStatistic.team_id == team_id,
                    TeamSeasonStatistic.league_id == league_id,
                    TeamSeasonStatistic.season == season,
                )
                .one_or_none()
            )
        season_stats = None
        if season_row is not None and season_row.played:
            def _ppg(played, wins, draws) -> float | None:
                if not played:
                    return None
                return round(((wins or 0) * 3 + (draws or 0)) / played, 2)

            season_stats = {
                "played": season_row.played,
                "wins": season_row.wins,
                "draws": season_row.draws,
                "losses": season_row.losses,
                "goals_for": season_row.goals_for,
                "goals_against": season_row.goals_against,
                "ppg": _ppg(season_row.played, season_row.wins, season_row.draws),
                "home_ppg": _ppg(season_row.home_played, season_row.home_wins, season_row.home_draws),
                "away_ppg": _ppg(season_row.away_played, season_row.away_wins, season_row.away_draws),
            }

        return {
            "version": FORM_WINDOWS_VERSION,
            "last5": last5,
            "season": season_stats,
        }
