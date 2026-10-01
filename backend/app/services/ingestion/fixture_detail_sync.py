"""Fixture detail sync: events, lineups, team statistics, player statistics.

Each sub-resource is coverage-gated per the fixture's league; unsupported
features are skipped gracefully and recorded in the sync-run stats.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.models import (
    Fixture,
    FixtureEvent,
    FixtureLineup,
    FixtureLineupPlayer,
    FixturePlayerStatistic,
    FixtureStatistic,
    League,
)
from app.services.api_football.client import FootballDataProvider
from app.services.api_football.parsing import to_int, to_str
from app.services.ingestion.coverage import coverage_allows
from app.services.ingestion.normalize import fixture_upsert, upsert_coach, upsert_player, upsert_team
from app.services.ingestion.stats_mapping import fixture_statistics_fields
from app.services.ingestion.sync_run import track_sync

logger = get_logger(__name__)


class FixtureDetailSyncService:
    def __init__(self, db: Session, provider: FootballDataProvider) -> None:
        self.db = db
        self.provider = provider

    def sync(self, fixture_id: int, *, skip_missing: bool = True) -> dict[str, int | list[str]]:
        """Ingest every covered detail resource for one fixture."""
        with track_sync(self.db, "sync_fixture_detail", params={"fixture": fixture_id}) as stats:
            fixture = self.db.get(Fixture, fixture_id)
            if fixture is None:
                payload = self.provider.get_fixtures(id=fixture_id)
                if payload.get("response"):
                    fixture = fixture_upsert(self.db, payload["response"][0])
                else:
                    raise LookupError(f"Fixture {fixture_id} not found at the provider")

            coverage = self._league_coverage(fixture)
            skipped: list[str] = []

            if coverage_allows(coverage, "events"):
                stats["events"] = self._sync_events(fixture)
            else:
                skipped.append("events")

            if coverage_allows(coverage, "lineups"):
                stats["lineups"] = self._sync_lineups(fixture)
            else:
                skipped.append("lineups")

            if coverage_allows(coverage, "statistics_fixtures"):
                stats["team_statistics"] = self._sync_team_statistics(fixture)
            else:
                skipped.append("statistics_fixtures")

            if coverage_allows(coverage, "statistics_players"):
                stats["player_statistics"] = self._sync_player_statistics(fixture)
            else:
                skipped.append("statistics_players")

            if skipped:
                logger.info("Fixture %s skipped (uncovered): %s", fixture_id, ", ".join(skipped))
                stats["skipped"] = skipped  # type: ignore[assignment]
            self.db.commit()
        return stats

    def _league_coverage(self, fixture: Fixture) -> dict | None:
        if fixture.league_id is None:
            return None
        league = self.db.get(League, fixture.league_id)
        return league.coverage if league else None

    def _sync_events(self, fixture: Fixture) -> int:
        payload = self.provider.get_fixture_events(fixture.id)
        existing = {
            (e.event_index)
            for e in self.db.query(FixtureEvent).filter(FixtureEvent.fixture_id == fixture.id)
        }
        count = 0
        for index, item in enumerate(payload.get("response", [])):
            if index in existing:
                continue
            player = upsert_player(self.db, item.get("player") or None) if item.get("player", {}).get("id") else None
            assist = upsert_player(self.db, item.get("assist") or None) if item.get("assist", {}).get("id") else None
            self.db.add(
                FixtureEvent(
                    fixture_id=fixture.id,
                    event_index=index,
                    team_id=to_int(item.get("team", {}).get("id")),
                    player_id=player.id if player else None,
                    player_name=to_str(item.get("player", {}).get("name")),
                    assist_id=assist.id if assist else None,
                    assist_name=to_str(item.get("assist", {}).get("name")),
                    event_type=to_str(item.get("type")),
                    detail=to_str(item.get("detail")),
                    comments=to_str(item.get("comments")),
                    time_elapsed=to_int(item.get("time", {}).get("elapsed")),
                    time_extra=to_int(item.get("time", {}).get("extra")),
                )
            )
            count += 1
        return count

    def _sync_lineups(self, fixture: Fixture) -> int:
        payload = self.provider.get_fixture_lineups(fixture.id)
        count = 0
        for item in payload.get("response", []):
            team_data = item.get("team", {}) or {}
            team = upsert_team(self.db, team_data)
            if team is None:
                continue
            coach = upsert_coach(self.db, item.get("coach"), team.id)
            lineup = (
                self.db.query(FixtureLineup)
                .filter(FixtureLineup.fixture_id == fixture.id, FixtureLineup.team_id == team.id)
                .one_or_none()
            )
            if lineup is None:
                lineup = FixtureLineup(fixture_id=fixture.id, team_id=team.id)
                self.db.add(lineup)
            lineup.formation = to_str(item.get("formation"))
            lineup.coach_id = coach.id if coach else None
            lineup.colors = item.get("colors")
            self.db.flush()

            known = {
                lp.player_id
                for lp in self.db.query(FixtureLineupPlayer).filter(
                    FixtureLineupPlayer.fixture_id == fixture.id,
                    FixtureLineupPlayer.team_id == team.id,
                )
            }
            starters = item.get("startXI") or []
            substitutes = item.get("substitutes") or []
            for is_starter, group in ((True, starters), (False, substitutes)):
                for entry in group:
                    player_data = entry.get("player") or {}
                    player = upsert_player(self.db, player_data)
                    if player is None or player.id in known:
                        continue
                    self.db.add(
                        FixtureLineupPlayer(
                            fixture_id=fixture.id,
                            team_id=team.id,
                            player_id=player.id,
                            player_name=to_str(player_data.get("name")),
                            shirt_number=to_int(player_data.get("number")),
                            position=to_str(player_data.get("pos")),
                            grid=to_str(player_data.get("grid")),
                            is_starter=is_starter,
                        )
                    )
                    count += 1
        return count

    def _sync_team_statistics(self, fixture: Fixture) -> int:
        payload = self.provider.get_fixture_statistics(fixture.id)
        count = 0
        for item in payload.get("response", []):
            team = upsert_team(self.db, item.get("team"))
            if team is None:
                continue
            known = {
                s.stat_type
                for s in self.db.query(FixtureStatistic).filter(
                    FixtureStatistic.fixture_id == fixture.id,
                    FixtureStatistic.team_id == team.id,
                )
            }
            for stat in item.get("statistics") or []:
                stat_type = to_str(stat.get("type"))
                if not stat_type or stat_type in known:
                    continue
                self.db.add(
                    FixtureStatistic(
                        fixture_id=fixture.id,
                        team_id=team.id,
                        stat_type=stat_type,
                        stat_value=to_str(stat.get("value")),
                    )
                )
                count += 1
        return count

    def _sync_player_statistics(self, fixture: Fixture) -> int:
        payload = self.provider.get_fixture_players(fixture.id)
        count = 0
        for team_item in payload.get("response", []):
            team = upsert_team(self.db, team_item.get("team"))
            if team is None:
                continue
            for entry in team_item.get("players") or []:
                player = upsert_player(self.db, entry.get("player"))
                if player is None:
                    continue
                for stats_block in entry.get("statistics") or []:
                    league_id = to_int(stats_block.get("league", {}).get("id"))
                    if league_id is not None and league_id != fixture.league_id:
                        continue  # ignore cross-competition blocks for this fixture
                    known = (
                        self.db.query(FixturePlayerStatistic)
                        .filter(
                            FixturePlayerStatistic.fixture_id == fixture.id,
                            FixturePlayerStatistic.team_id == team.id,
                            FixturePlayerStatistic.player_id == player.id,
                        )
                        .one_or_none()
                    )
                    if known is not None:
                        continue
                    self.db.add(
                        FixturePlayerStatistic(
                            fixture_id=fixture.id,
                            team_id=team.id,
                            player_id=player.id,
                            player_name=to_str(entry.get("player", {}).get("name")),
                            **fixture_statistics_fields(stats_block),
                        )
                    )
                    count += 1
        return count
