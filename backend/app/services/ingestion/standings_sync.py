"""Standings sync — also seeds `team_season_statistics` (the analytics baseline)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.models import Standing, TeamSeasonStatistic
from app.services.api_football.client import FootballDataProvider
from app.services.api_football.parsing import parse_datetime_utc, to_int, to_str
from app.services.ingestion.normalize import upsert_team
from app.services.ingestion.sync_run import track_sync


def _row_block(block: dict) -> dict:
    goals = block.get("goals") or {}
    return {
        "played": to_int(block.get("played")),
        "wins": to_int(block.get("win")),
        "draws": to_int(block.get("draw")),
        "losses": to_int(block.get("lose")),
        "goals_for": to_int(goals.get("for")),
        "goals_against": to_int(goals.get("against")),
    }


class StandingsSyncService:
    def __init__(self, db: Session, provider: FootballDataProvider) -> None:
        self.db = db
        self.provider = provider

    def sync_league_season(self, league_id: int, season: int) -> dict[str, int]:
        from app.db.models import League

        with track_sync(self.db, "sync_standings", params={"league": league_id, "season": season}) as stats:
            coverage = None
            league = self.db.get(League, league_id)
            if league is not None:
                coverage = league.coverage
            if not coverage_allows_standings(coverage):
                stats["skipped"] = "standings not covered for this league"
                return stats

            payload = self.provider.get_standings(league=league_id, season=season)
            for league_item in payload.get("response", []):
                league_data = league_item.get("league", {}) or {}
                groups = league_data.get("standings") or []
                for group in groups:
                    for row in group:
                        team = upsert_team(self.db, row.get("team"))
                        if team is None:
                            continue
                        season_year = to_int(league_data.get("season")) or season
                        self._upsert_standing(league_id, season_year, row, team.id, stats)
                        self._upsert_team_season_stats(league_id, season_year, row, team.id)
            self.db.commit()
        return stats

    def _upsert_standing(self, league_id: int, season: int, row: dict, team_id: int, stats: dict) -> None:
        standing = (
            self.db.query(Standing)
            .filter(
                Standing.league_id == league_id,
                Standing.season == season,
                Standing.team_id == team_id,
            )
            .one_or_none()
        )
        if standing is None:
            standing = Standing(league_id=league_id, season=season, team_id=team_id, rank=to_int(row.get("rank")) or 0)
            self.db.add(standing)
        standing.rank = to_int(row.get("rank")) or standing.rank
        standing.points = to_int(row.get("points"))
        standing.goals_diff = to_int(row.get("goals_diff"))
        standing.form = to_str(row.get("form"))
        standing.group_name = to_str(row.get("group"))
        standing.status = to_str(row.get("status"))
        standing.description = to_str(row.get("description"))
        for scope in ("all", "home", "away"):
            for key, value in _row_block(row.get(scope) or {}).items():
                setattr(standing, f"{scope}_{key}", value)
        standing.source_updated_at = parse_datetime_utc(row.get("update"))
        stats["standings"] = stats.get("standings", 0) + 1

    def _upsert_team_season_stats(self, league_id: int, season: int, row: dict, team_id: int) -> None:
        record = (
            self.db.query(TeamSeasonStatistic)
            .filter(
                TeamSeasonStatistic.team_id == team_id,
                TeamSeasonStatistic.league_id == league_id,
                TeamSeasonStatistic.season == season,
            )
            .one_or_none()
        )
        if record is None:
            record = TeamSeasonStatistic(team_id=team_id, league_id=league_id, season=season)
            self.db.add(record)
        for key, value in _row_block(row.get("all") or {}).items():
            setattr(record, key, value)
        for scope in ("home", "away"):
            for key, value in _row_block(row.get(scope) or {}).items():
                setattr(record, f"{scope}_{key}", value)
        record.form = to_str(row.get("form"))


def coverage_allows_standings(coverage: dict | None) -> bool:
    from app.services.ingestion.coverage import coverage_allows

    return coverage_allows(coverage, "standings")
