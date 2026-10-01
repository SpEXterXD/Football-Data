"""Season player sync: player master data + `player_season_statistics`."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.models import PlayerSeasonStatistic
from app.services.api_football.client import FootballDataProvider
from app.services.api_football.parsing import to_int
from app.services.ingestion.normalize import upsert_player, upsert_team
from app.services.ingestion.stats_mapping import season_statistics_fields
from app.services.ingestion.sync_run import track_sync


class PlayersSyncService:
    def __init__(self, db: Session, provider: FootballDataProvider) -> None:
        self.db = db
        self.provider = provider

    def sync_team_season(self, team_id: int, season: int, league_id: int | None = None) -> dict[str, int]:
        with track_sync(self.db, "sync_players", params={"team": team_id, "season": season}) as stats:
            page = 1
            while True:
                payload = self.provider.get_players(team=team_id, season=season, page=page)
                for item in payload.get("response", []):
                    player = upsert_player(self.db, item.get("player"))
                    if player is None:
                        continue
                    for stats_block in item.get("statistics") or []:
                        block_league = to_int(stats_block.get("league", {}).get("id"))
                        if league_id is not None and block_league != league_id:
                            continue
                        block_team = upsert_team(self.db, stats_block.get("team"))
                        self._upsert(
                            player.id,
                            block_team.id if block_team else None,
                            block_league,
                            season,
                            stats_block,
                            stats,
                        )
                paging = payload.get("paging") or {}
                total = to_int(paging.get("total")) or 1
                current = to_int(paging.get("current")) or page
                if current >= total:
                    break
                page = current + 1
            self.db.commit()
        return stats

    def _upsert(
        self,
        player_id: int,
        team_id: int | None,
        league_id: int | None,
        season: int,
        stats_block: dict,
        stats: dict,
    ) -> None:
        record = (
            self.db.query(PlayerSeasonStatistic)
            .filter(
                PlayerSeasonStatistic.player_id == player_id,
                PlayerSeasonStatistic.team_id == team_id,
                PlayerSeasonStatistic.league_id == league_id,
                PlayerSeasonStatistic.season == season,
            )
            .one_or_none()
        )
        if record is None:
            record = PlayerSeasonStatistic(
                player_id=player_id, team_id=team_id, league_id=league_id, season=season
            )
            self.db.add(record)
        for column, value in season_statistics_fields(stats_block).items():
            setattr(record, column, value)
        stats["player_statistics"] = stats.get("player_statistics", 0) + 1
