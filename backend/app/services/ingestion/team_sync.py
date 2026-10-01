"""Team (+venue) sync per competition season."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.services.api_football.client import FootballDataProvider
from app.services.ingestion.normalize import upsert_team
from app.services.ingestion.sync_run import track_sync


class TeamSyncService:
    def __init__(self, db: Session, provider: FootballDataProvider) -> None:
        self.db = db
        self.provider = provider

    def sync_league_season(self, league_id: int, season: int) -> dict[str, int]:
        with track_sync(self.db, "sync_teams", params={"league": league_id, "season": season}) as stats:
            payload = self.provider.get_teams(league=league_id, season=season)
            for item in payload.get("response", []):
                if upsert_team(self.db, item.get("team"), item.get("venue")) is not None:
                    stats["teams"] = stats.get("teams", 0) + 1
            self.db.commit()
        return stats
