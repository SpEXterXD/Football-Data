"""V1 rule-based system insights (spec §9) + dashboard trending by recent-form delta.

Rules are data (thresholds in `config.py`), emit typed objects
(code/severity/title/body/entity/evidence), and are computed from the same
tables the rest of the app reads; nothing is invented.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.db.models import Fixture, FixturePlayerStatistic, TeamSeasonStatistic
from app.services.analytics.config import (
    INSIGHT_MAX_PER_LEAGUE,
    INSIGHT_RULES_VERSION,
    INSIGHT_THRESHOLDS,
    TRENDING_VERSION,
    TRENDING_WINDOW,
)


@dataclass(frozen=True)
class Insight:
    code: str
    severity: str  # positive|negative|warning|info
    entity_type: str  # team|player
    entity_id: int
    entity_name: str
    title: str
    body: str
    evidence: dict

    def as_dict(self) -> dict:
        return {
            "code": self.code,
            "severity": self.severity,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "entity_name": self.entity_name,
            "title": self.title,
            "body": self.body,
            "evidence": self.evidence,
        }


def _team_finished_fixtures(db: Session, league_id: int, season: int) -> dict[int, list[Fixture]]:
    """All finished fixtures for the league-season, oldest → newest, grouped per team."""
    fixtures = (
        db.query(Fixture)
        .filter(Fixture.league_id == league_id, Fixture.season == season, Fixture.status_short == "FT")
        .order_by(Fixture.date_utc.asc())
        .all()
    )
    per_team: dict[int, list[Fixture]] = defaultdict(list)
    for fixture in fixtures:
        if fixture.home_team_id:
            per_team[fixture.home_team_id].append(fixture)
        if fixture.away_team_id:
            per_team[fixture.away_team_id].append(fixture)
    return per_team


def _result(fixture: Fixture, team_id: int) -> tuple[str, int, int]:
    is_home = fixture.home_team_id == team_id
    gf = (fixture.home_goals if is_home else fixture.away_goals) or 0
    ga = (fixture.away_goals if is_home else fixture.home_goals) or 0
    return ("W" if gf > ga else "L" if gf < ga else "D"), gf, ga


class InsightService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self._team_fixtures_cache: dict[tuple[int, int], tuple[dict[int, list[Fixture]], dict[int, str]]] = {}

    def _finished_with_names(
        self, league_id: int, season: int
    ) -> tuple[dict[int, list[Fixture]], dict[int, str]]:
        key = (league_id, season)
        if key not in self._team_fixtures_cache:
            from app.db.models import Team

            per_team = _team_finished_fixtures(self.db, league_id, season)
            name_lookup = (
                {t.id: t.name for t in self.db.query(Team).filter(Team.id.in_(per_team.keys()))}
                if per_team
                else {}
            )
            self._team_fixtures_cache[key] = (per_team, name_lookup)
        return self._team_fixtures_cache[key]

    # ------------------------------------------------------------- team rules

    def _team_insights(self, league_id: int, season: int) -> list[Insight]:
        insights: list[Insight] = []
        per_team, name_lookup = self._finished_with_names(league_id, season)

        t = INSIGHT_THRESHOLDS
        for team_id, fixtures in per_team.items():
            name = name_lookup.get(team_id, f"Team {team_id}")
            window = int(t["team_win_streak"]["window"])
            recent = fixtures[-window:]
            results = [_result(f, team_id) for f in recent]

            wins = sum(1 for r, _gf, _ga in results if r == "W")
            if wins >= t["team_win_streak"]["min_wins"]:
                insights.append(
                    Insight(
                        code="team_win_streak",
                        severity="positive",
                        entity_type="team",
                        entity_id=team_id,
                        entity_name=name,
                        title=f"{name} on a strong run",
                        body=f"{name} has won {wins} of its last {window} matches.",
                        evidence={"wins": wins, "window": window},
                    )
                )

            unbeaten = int(t["team_unbeaten_run"]["min_unbeaten"])
            non_losses = sum(1 for r, _gf, _ga in results if r != "L")
            if non_losses >= unbeaten and wins < t["team_win_streak"]["min_wins"]:
                insights.append(
                    Insight(
                        code="team_unbeaten_run",
                        severity="positive",
                        entity_type="team",
                        entity_id=team_id,
                        entity_name=name,
                        title=f"{name} is hard to beat",
                        body=f"{name} is unbeaten in {non_losses} of its last {window} matches.",
                        evidence={"unbeaten": non_losses, "window": window},
                    )
                )

            conceded_run = 0
            for _r, _gf, ga in reversed(results):
                if ga > 0:
                    conceded_run += 1
                else:
                    break
            if conceded_run >= t["team_conceded_streak"]["min_consecutive"]:
                insights.append(
                    Insight(
                        code="team_conceded_streak",
                        severity="negative",
                        entity_type="team",
                        entity_id=team_id,
                        entity_name=name,
                        title=f"{name} leaking goals",
                        body=f"{name} has conceded in {conceded_run} consecutive matches.",
                        evidence={"consecutive_conceded": conceded_run},
                    )
                )

        # home/away PPG gap from the aggregate table
        gap_cfg = t["team_home_away_gap"]
        rows = (
            self.db.query(TeamSeasonStatistic)
            .filter(TeamSeasonStatistic.league_id == league_id, TeamSeasonStatistic.season == season)
            .all()
        )
        for row in rows:
            if (row.home_played or 0) >= gap_cfg["min_matches"] and (row.away_played or 0) >= gap_cfg["min_matches"]:
                home_ppg = ((row.home_wins or 0) * 3 + (row.home_draws or 0)) / row.home_played
                away_ppg = ((row.away_wins or 0) * 3 + (row.away_draws or 0)) / row.away_played
                if home_ppg - away_ppg > gap_cfg["min_ppg_gap"]:
                    name = name_lookup.get(row.team_id, f"Team {row.team_id}")
                    insights.append(
                        Insight(
                            code="team_home_away_gap",
                            severity="info",
                            entity_type="team",
                            entity_id=row.team_id,
                            entity_name=name,
                            title=f"{name} is a home-side team",
                            body=(
                                f"{name} performs significantly better at home than away "
                                f"({home_ppg:.2f} vs {away_ppg:.2f} points per game)."
                            ),
                            evidence={"home_ppg": round(home_ppg, 2), "away_ppg": round(away_ppg, 2)},
                        )
                    )
        return insights

    # ----------------------------------------------------------- player rules

    def _player_insights(self, league_id: int, season: int) -> list[Insight]:
        from app.db.models import Player

        rows = (
            self.db.query(
                FixturePlayerStatistic.player_id,
                FixturePlayerStatistic.rating,
                FixturePlayerStatistic.goals,
                Fixture.date_utc,
            )
            .join(Fixture, FixturePlayerStatistic.fixture_id == Fixture.id)
            .filter(
                Fixture.league_id == league_id,
                Fixture.season == season,
                Fixture.status_short == "FT",
            )
            .order_by(FixturePlayerStatistic.player_id, Fixture.date_utc.asc())
            .all()
        )
        if not rows:
            return []

        per_player: dict[int, list[tuple[float | None, int | None]]] = defaultdict(list)
        for player_id, rating, goals, _date in rows:
            per_player[player_id].append((float(rating) if rating is not None else None, goals or 0))

        names = {p.id: p.name for p in self.db.query(Player).filter(Player.id.in_(per_player.keys()))}
        insights: list[Insight] = []
        cfg = INSIGHT_THRESHOLDS

        for player_id, matches in per_player.items():
            ratings = [r for r, _g in matches if r is not None]
            if len(ratings) >= cfg["player_rating_surge"]["min_matches"]:
                season_avg = sum(ratings) / len(ratings)
                recent = ratings[-int(cfg["player_rating_surge"]["window"]):]
                recent_avg = sum(recent) / len(recent)
                if season_avg > 0 and recent_avg > season_avg * (1 + cfg["player_rating_surge"]["surge_ratio"]):
                    pct = round((recent_avg / season_avg - 1) * 100, 1)
                    name = names.get(player_id, f"Player {player_id}")
                    insights.append(
                        Insight(
                            code="player_rating_surge",
                            severity="positive",
                            entity_type="player",
                            entity_id=player_id,
                            entity_name=name,
                            title=f"{name} trending up",
                            body=(
                                f"{name}'s rolling rating is {pct}% above season average "
                                f"({recent_avg:.2f} vs {season_avg:.2f})."
                            ),
                            evidence={"recent_avg": round(recent_avg, 2), "season_avg": round(season_avg, 2)},
                        )
                    )

            goals_recent = sum(g for _r, g in matches[-int(cfg["player_goal_streak"]["window"]):])
            if goals_recent >= cfg["player_goal_streak"]["min_goals"]:
                name = names.get(player_id, f"Player {player_id}")
                insights.append(
                    Insight(
                        code="player_goal_streak",
                        severity="positive",
                        entity_type="player",
                        entity_id=player_id,
                        entity_name=name,
                        title=f"{name} is scoring freely",
                        body=f"{name} has scored {goals_recent} goals in their last "
                        f"{int(cfg['player_goal_streak']['window'])} matches.",
                        evidence={"goals": goals_recent, "window": int(cfg["player_goal_streak"]["window"])},
                    )
                )
        return insights

    # ---------------------------------------------------------------- public

    def league_insights(self, league_id: int, season: int, limit: int = INSIGHT_MAX_PER_LEAGUE) -> dict:
        insights = self._team_insights(league_id, season) + self._player_insights(league_id, season)
        severity_order = {"negative": 0, "warning": 1, "positive": 2, "info": 3}
        insights.sort(key=lambda i: severity_order.get(i.severity, 4))
        return {
            "version": INSIGHT_RULES_VERSION,
            "results": [i.as_dict() for i in insights[:limit]],
            "total": len(insights),
        }

    def league_trending(self, league_id: int, season: int) -> dict:
        """Simple recent-form deltas: PPG over recent matches vs the preceding block.

        Early in a season (fewer than 2×window finished matches) the split falls back
        to halving whatever each team has, so deltas exist from 4 matches onward.
        """
        per_team, name_lookup = self._finished_with_names(league_id, season)
        w = TRENDING_WINDOW

        def ppg(fixtures: list[Fixture], team_id: int) -> float | None:
            if not fixtures:
                return None

            def points_of(f: Fixture) -> int:
                result = _result(f, team_id)[0]
                return 3 if result == "W" else 1 if result == "D" else 0

            return round(sum(points_of(f) for f in fixtures) / len(fixtures), 2)

        rows = []
        for team_id, fixtures in per_team.items():
            n = len(fixtures)
            if n >= 2 * w:
                recent, previous = fixtures[-w:], fixtures[-2 * w : -w]
            elif n >= 4:
                split = n // 2
                recent, previous = fixtures[split:], fixtures[:split]
            else:
                continue
            recent_ppg, previous_ppg = ppg(recent, team_id), ppg(previous, team_id)
            if recent_ppg is None or previous_ppg is None:
                continue
            rows.append(
                {
                    "team_id": team_id,
                    "team_name": name_lookup.get(team_id, f"Team {team_id}"),
                    "recent_ppg": recent_ppg,
                    "previous_ppg": previous_ppg,
                    "delta": round(recent_ppg - previous_ppg, 2),
                    "matches_compared": len(recent) + len(previous),
                }
            )
        rows.sort(key=lambda r: r["delta"], reverse=True)
        return {
            "version": TRENDING_VERSION,
            "window": w,
            "rising": rows[:3],
            "falling": sorted(rows, key=lambda r: r["delta"])[:3],
        }
