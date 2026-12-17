"""Comparison services (spec §6, V1 deterministic verdicts via a rule table).

Rules are data (`config.py`), claims are emitted only when the relative delta
clears the rule's threshold, and the final verdict is a count of claims won.
No LLM and no scattered strings.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.db.models import Fixture, Player, PlayerSeasonStatistic, Team, TeamSeasonStatistic
from app.services.analytics.config import (
    COMPARISON_THRESHOLDS_VERSION,
    DEFAULT_CLAIM_THRESHOLD,
    H2H_MAX_MATCHES,
    PLAYER_COMPARISON_RULES,
    TEAM_COMPARISON_RULES,
)
from app.services.analytics.team_form import TeamFormService


@dataclass(frozen=True)
class ComparisonRule:
    metric: str
    label: str
    higher_is_better: bool
    threshold: float
    template: str


def _rules(raw: tuple[dict, ...]) -> list[ComparisonRule]:
    return [
        ComparisonRule(
            metric=r["metric"],
            label=r["label"],
            higher_is_better=r["higher_is_better"],
            threshold=r.get("threshold", DEFAULT_CLAIM_THRESHOLD),
            template=r["template"],
        )
        for r in raw
    ]


def _fmt(value: float | None) -> str:
    if value is None:
        return "N/A"
    return f"{value:.2f}".rstrip("0").rstrip(".")


class _Subject:
    """One side of a comparison: identity + named metric values."""

    def __init__(self, subject_id: int, name: str, metrics: dict[str, float | None]):
        self.id = subject_id
        self.name = name
        self.metrics = metrics


def _evaluate(rules: list[ComparisonRule], a: _Subject, b: _Subject) -> tuple[list[dict], dict]:
    claims: list[dict] = []
    wins = {a.id: 0, b.id: 0}
    for rule in rules:
        va, vb = a.metrics.get(rule.metric), b.metrics.get(rule.metric)
        if va is None or vb is None:
            continue
        denom = max(abs(va), abs(vb), 1e-9)
        edge = (va - vb) if rule.higher_is_better else (vb - va)
        relative = edge / denom
        if abs(relative) < rule.threshold:
            continue
        winner = a if edge > 0 else b
        wins[winner.id] += 1
        claims.append(
            {
                "metric": rule.metric,
                "label": rule.label,
                "winner_id": winner.id,
                "winner_name": winner.name,
                "delta": round(abs(va - vb), 2),
                "text": rule.template.format(
                    winner=winner.name, a=_fmt(va), b=_fmt(vb)
                ),
            }
        )
    if wins[a.id] == wins[b.id]:
        verdict = {"winner_id": None, "winner_name": None, "text": "Evenly matched on the measured metrics."}
    else:
        winner = a if wins[a.id] > wins[b.id] else b
        verdict = {
            "winner_id": winner.id,
            "winner_name": winner.name,
            "text": f"{winner.name} leads the comparison ({max(wins.values())} of {len(claims)} claims).",
        }
    return claims, {**verdict, "claims_a": wins[a.id], "claims_b": wins[b.id]}


class PlayerComparisonService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def compare(
        self, player_a_id: int, player_b_id: int, season: int | None = None, league_id: int | None = None
    ) -> dict:
        subjects: list[_Subject] = []
        for pid in (player_a_id, player_b_id):
            player = self.db.get(Player, pid)
            if player is None:
                raise LookupError(f"Player {pid} not found")
            stats_query = self.db.query(PlayerSeasonStatistic).filter(PlayerSeasonStatistic.player_id == pid)
            if season is not None:
                stats_query = stats_query.filter(PlayerSeasonStatistic.season == season)
            if league_id is not None:
                stats_query = stats_query.filter(PlayerSeasonStatistic.league_id == league_id)
            stats = stats_query.order_by(PlayerSeasonStatistic.season.desc()).first()
            subjects.append(_Subject(pid, player.name, _player_metrics(stats)))

        claims, verdict = _evaluate(_rules(PLAYER_COMPARISON_RULES), subjects[0], subjects[1])
        return {
            "version": COMPARISON_THRESHOLDS_VERSION,
            "subject_a": _subject_dict(subjects[0]),
            "subject_b": _subject_dict(subjects[1]),
            "claims": claims,
            "verdict": verdict,
        }


def _player_metrics(stats: PlayerSeasonStatistic | None) -> dict[str, float | None]:
    if stats is None:
        return {}
    minutes = float(stats.minutes) if stats.minutes else None

    def per90(total: int | None) -> float | None:
        if total is None or not minutes:
            return None
        return round(90.0 * total / minutes, 2)

    def pct(numer: int | None, denom: int | None) -> float | None:
        if numer is None or not denom:
            return None
        return round(100.0 * numer / denom, 1)

    tackles_int = None
    if stats.tackles_total is not None or stats.tackles_interceptions is not None:
        tackles_int = per90((stats.tackles_total or 0) + (stats.tackles_interceptions or 0))

    return {
        "rating": float(stats.rating) if stats.rating is not None else None,
        "goals_per_90": per90(stats.goals),
        "assists_per_90": per90(stats.assists),
        "shots_on_target_pct": pct(stats.shots_on, stats.shots_total),
        "key_passes_per_90": per90(stats.passes_key),
        "dribbles_success_pct": pct(stats.dribbles_success, stats.dribbles_attempts),
        "tackles_interceptions_per_90": tackles_int,
        "duels_won_pct": pct(stats.duels_won, stats.duels_total),
    }


def _subject_dict(subject: _Subject) -> dict:
    return {"id": subject.id, "name": subject.name, "metrics": subject.metrics}


class TeamComparisonService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def compare(self, team_a_id: int, team_b_id: int, season: int | None = None, league_id: int | None = None) -> dict:
        subjects: list[_Subject] = []
        for tid in (team_a_id, team_b_id):
            team = self.db.get(Team, tid)
            if team is None:
                raise LookupError(f"Team {tid} not found")
            stats_query = self.db.query(TeamSeasonStatistic).filter(TeamSeasonStatistic.team_id == tid)
            if season is not None:
                stats_query = stats_query.filter(TeamSeasonStatistic.season == season)
            if league_id is not None:
                stats_query = stats_query.filter(TeamSeasonStatistic.league_id == league_id)
            stats = stats_query.order_by(TeamSeasonStatistic.season.desc()).first()
            form = TeamFormService(self.db).form_summary(tid, league_id, season)
            form_ppg = (form.get("last5") or {}).get("ppg")
            subjects.append(_Subject(tid, team.name, _team_metrics(stats, form_ppg)))

        claims, verdict = _evaluate(_rules(TEAM_COMPARISON_RULES), subjects[0], subjects[1])
        h2h = self._h2h(team_a_id, team_b_id)
        return {
            "version": COMPARISON_THRESHOLDS_VERSION,
            "subject_a": _subject_dict(subjects[0]),
            "subject_b": _subject_dict(subjects[1]),
            "claims": claims,
            "verdict": verdict,
            "h2h": h2h,
        }

    def _h2h(self, team_a_id: int, team_b_id: int) -> dict:
        fixtures = (
            self.db.query(Fixture)
            .filter(
                or_(
                    (Fixture.home_team_id == team_a_id) & (Fixture.away_team_id == team_b_id),
                    (Fixture.home_team_id == team_b_id) & (Fixture.away_team_id == team_a_id),
                ),
                Fixture.status_short == "FT",
            )
            .order_by(Fixture.date_utc.desc())
            .limit(H2H_MAX_MATCHES)
            .all()
        )
        a_wins = b_wins = draws = goals_a = goals_b = 0
        last_meeting = None
        biggest = None
        for f in fixtures:
            a_home = f.home_team_id == team_a_id
            gf = (f.home_goals if a_home else f.away_goals) or 0
            ga = (f.away_goals if a_home else f.home_goals) or 0
            goals_a += gf
            goals_b += ga
            if gf > ga:
                a_wins += 1
            elif gf < ga:
                b_wins += 1
            else:
                draws += 1
            meeting = {
                "fixture_id": f.id,
                "date_utc": f.date_utc.isoformat() if f.date_utc else None,
                "home_team_id": f.home_team_id,
                "away_team_id": f.away_team_id,
                "home_goals": f.home_goals,
                "away_goals": f.away_goals,
            }
            if last_meeting is None:
                last_meeting = meeting
            margin = abs(gf - ga)
            if biggest is None or margin > biggest["margin"]:
                biggest = {**meeting, "margin": margin}

        if not fixtures:
            return {"played": 0, "note": "No finished head-to-head matches in the current data."}

        return {
            "played": len(fixtures),
            "a_wins": a_wins,
            "b_wins": b_wins,
            "draws": draws,
            "goals_a": goals_a,
            "goals_b": goals_b,
            "last_meeting": last_meeting,
            "biggest": biggest,
        }


def _team_metrics(stats: TeamSeasonStatistic | None, form_ppg: float | None) -> dict[str, float | None]:
    if stats is None:
        return {}

    def per_game(total: int | None) -> float | None:
        if total is None or not stats.played:
            return None
        return round(total / stats.played, 2)

    def split_ppg(played: int | None, wins: int | None, draws: int | None) -> float | None:
        if not played:
            return None
        return round(((wins or 0) * 3 + (draws or 0)) / played, 2)

    goals_diff = None
    if stats.goals_for is not None and stats.goals_against is not None and stats.played:
        goals_diff = round((stats.goals_for - stats.goals_against) / stats.played, 2)

    return {
        "ppg": split_ppg(stats.played, stats.wins, stats.draws),
        "goals_for_per_game": per_game(stats.goals_for),
        "goals_against_per_game": per_game(stats.goals_against),
        "goals_diff_per_game": goals_diff,
        "home_ppg": split_ppg(stats.home_played, stats.home_wins, stats.home_draws),
        "away_ppg": split_ppg(stats.away_played, stats.away_wins, stats.away_draws),
        "form_ppg": form_ppg,
    }
