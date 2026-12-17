"""Team strength decomposition (spec §6, team-score-v1): attack, defense, consistency.

All rates are league-normalized against `team_season_statistics` rows for the
same league+season, so the score is relative to the competition, not absolute.
"""

from __future__ import annotations

import statistics

from sqlalchemy.orm import Session

from app.db.models import Fixture, Team, TeamSeasonStatistic
from app.services.analytics.config import (
    MIN_TEAM_MATCHES,
    TEAM_ATTACK_SPAN,
    TEAM_COMPONENT_WEIGHTS,
    TEAM_CONSISTENCY_MAX_STD,
    TEAM_DEFENSE_SPAN,
    TEAM_SCORE_VERSION,
)


def _rate(total: int | None, played: int | None) -> float | None:
    if total is None or not played:
        return None
    return total / played


class TeamStrengthService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _league_averages(self, league_id: int, season: int) -> dict:
        rows = (
            self.db.query(TeamSeasonStatistic)
            .filter(
                TeamSeasonStatistic.league_id == league_id,
                TeamSeasonStatistic.season == season,
                TeamSeasonStatistic.played.isnot(None),
                TeamSeasonStatistic.played > 0,
            )
            .all()
        )
        gf_rates = [r.goals_for / r.played for r in rows if r.goals_for is not None]
        ga_rates = [r.goals_against / r.played for r in rows if r.goals_against is not None]
        return {
            "teams": len(rows),
            "avg_goals_for_per_game": round(sum(gf_rates) / len(gf_rates), 3) if gf_rates else None,
            "avg_goals_against_per_game": round(sum(ga_rates) / len(ga_rates), 3) if ga_rates else None,
        }

    def _result_points(self, fixture: Fixture, team_id: int) -> int:
        is_home = fixture.home_team_id == team_id
        gf = (fixture.home_goals if is_home else fixture.away_goals) or 0
        ga = (fixture.away_goals if is_home else fixture.home_goals) or 0
        return 3 if gf > ga else 1 if gf == ga else 0

    def strength(self, team_id: int, league_id: int | None = None, season: int | None = None) -> dict:
        team = self.db.get(Team, team_id)
        if team is None:
            raise LookupError(f"Team {team_id} not found")

        stats_query = self.db.query(TeamSeasonStatistic).filter(TeamSeasonStatistic.team_id == team_id)
        if season is not None:
            stats_query = stats_query.filter(TeamSeasonStatistic.season == season)
        if league_id is not None:
            stats_query = stats_query.filter(TeamSeasonStatistic.league_id == league_id)
        stats = stats_query.order_by(TeamSeasonStatistic.season.desc()).first()
        if stats is None:
            return {
                "version": TEAM_SCORE_VERSION,
                "overall": None,
                "components": {},
                "weights_version": TEAM_SCORE_VERSION,
                "sample": None,
                "note": "No stored season statistics for this team yet.",
            }

        resolved_league = league_id or stats.league_id
        resolved_season = season or stats.season
        league_avg = (
            self._league_averages(resolved_league, resolved_season)
            if resolved_league is not None and resolved_season is not None
            else {"teams": 0, "avg_goals_for_per_game": None, "avg_goals_against_per_game": None}
        )

        played = stats.played
        gf_rate = _rate(stats.goals_for, played)
        ga_rate = _rate(stats.goals_against, played)

        attack = defense = None
        if gf_rate is not None and league_avg["avg_goals_for_per_game"]:
            ceiling = league_avg["avg_goals_for_per_game"] * TEAM_ATTACK_SPAN
            attack = round(min(100.0, 100.0 * gf_rate / ceiling), 1) if ceiling > 0 else None
        if ga_rate is not None and league_avg["avg_goals_against_per_game"]:
            # invert: 0 conceded → 100, league average → 50, 2× average → 0
            avg_ga = league_avg["avg_goals_against_per_game"]
            inverted = TEAM_DEFENSE_SPAN * avg_ga - ga_rate
            defense = round(min(100.0, max(0.0, 100.0 * inverted / avg_ga)), 1) if avg_ga > 0 else None

        consistency = None
        if played is not None and played >= MIN_TEAM_MATCHES:
            # Same league-season only: cup/other-competition matches must not
            # leak into a league-season consistency measure (fixed in team-score-v2).
            finished_query = (
                self.db.query(Fixture)
                .filter(
                    (Fixture.home_team_id == team_id) | (Fixture.away_team_id == team_id),
                    Fixture.status_short == "FT",
                )
            )
            if resolved_league is not None:
                finished_query = finished_query.filter(Fixture.league_id == resolved_league)
            if resolved_season is not None:
                finished_query = finished_query.filter(Fixture.season == resolved_season)
            finished = finished_query.order_by(Fixture.date_utc.asc()).all()
            points = [self._result_points(f, team_id) for f in finished]
            if len(points) >= MIN_TEAM_MATCHES:
                std = statistics.pstdev(points)
                consistency = round(100.0 * (1.0 - min(1.0, std / TEAM_CONSISTENCY_MAX_STD)), 1)

        components = {
            "attack": {"score": attack, "weight": TEAM_COMPONENT_WEIGHTS["attack"],
                       "inputs": {"goals_for_per_game": round(gf_rate, 2) if gf_rate is not None else None}},
            "defense": {"score": defense, "weight": TEAM_COMPONENT_WEIGHTS["defense"],
                        "inputs": {"goals_against_per_game": round(ga_rate, 2) if ga_rate is not None else None}},
            "consistency": {"score": consistency, "weight": TEAM_COMPONENT_WEIGHTS["consistency"],
                            "inputs": {"played": played}},
        }

        available = {k: c["score"] for k, c in components.items() if c["score"] is not None}
        total_weight = sum(c["weight"] for c in components.values() if c["score"] is not None)
        overall = (
            round(sum(components[k]["weight"] * v for k, v in available.items()) / total_weight, 1)
            if total_weight > 0
            else None
        )

        return {
            "version": TEAM_SCORE_VERSION,
            "overall": overall,
            "components": components,
            "weights_version": TEAM_SCORE_VERSION,
            "sample": {"played": played, "league_teams_sampled": league_avg["teams"]},
            "league_context": {
                "avg_goals_for_per_game": league_avg["avg_goals_for_per_game"],
                "avg_goals_against_per_game": league_avg["avg_goals_against_per_game"],
            },
        }
