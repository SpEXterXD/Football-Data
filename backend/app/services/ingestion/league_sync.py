"""League + season sync (including coverage metadata)."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.services.api_football.client import FootballDataProvider
from app.services.ingestion.normalize import upsert_league
from app.services.ingestion.sync_run import track_sync


class LeagueSyncService:
    def __init__(self, db: Session, provider: FootballDataProvider) -> None:
        self.db = db
        self.provider = provider

    def sync_all(self, **filters: Any) -> dict[str, Any]:
        """Sync leagues matching filters (e.g. current=true, country=England, id=...)."""
        with track_sync(self.db, "sync_leagues", params=filters or None) as stats:
            payload = self.provider.get_leagues(**filters)
            for item in payload.get("response", []):
                upsert_league(self.db, item)
                stats["leagues"] = stats.get("leagues", 0) + 1
            self.db.commit()
        return stats

    def sync_one(self, league_id: int) -> dict[str, Any]:
        return self.sync_all(id=league_id)
