"""Fixture sync: whole seasons, single dates, batched id pulls, and live polling."""

from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from app.services.api_football.client import FootballDataProvider
from app.services.ingestion.normalize import fixture_upsert
from app.services.ingestion.sync_run import track_sync


class FixtureSyncService:
    def __init__(self, db: Session, provider: FootballDataProvider) -> None:
        self.db = db
        self.provider = provider

    def sync_season(self, league_id: int, season: int) -> dict[str, int]:
        with track_sync(self.db, "sync_fixtures", params={"league": league_id, "season": season}) as stats:
            payload = self.provider.get_fixtures(league=league_id, season=season)
            for item in payload.get("response", []):
                fixture_upsert(self.db, item)
                stats["fixtures"] = stats.get("fixtures", 0) + 1
            self.db.commit()
        return stats

    def sync_date(self, day: date) -> dict[str, int]:
        with track_sync(self.db, "sync_fixtures_date", params={"date": day.isoformat()}) as stats:
            payload = self.provider.get_fixtures(date=day.isoformat())
            for item in payload.get("response", []):
                fixture_upsert(self.db, item)
                stats["fixtures"] = stats.get("fixtures", 0) + 1
            self.db.commit()
        return stats

    def sync_by_ids(self, fixture_ids: list[int]) -> dict[str, int]:
        """Batched retrieval — the provider accepts many ids per request."""
        with track_sync(self.db, "sync_fixtures_ids", params={"count": len(fixture_ids)}) as stats:
            for item in self.provider.get_fixtures_by_ids(fixture_ids):
                fixture_upsert(self.db, item)
                stats["fixtures"] = stats.get("fixtures", 0) + 1
            self.db.commit()
        return stats

    def sync_live(self) -> dict[str, int]:
        """Poll in-play fixtures. Cheap no-op when nothing is live upstream."""
        with track_sync(self.db, "sync_live", params={"live": "all"}) as stats:
            payload = self.provider.get_fixtures(live="all")
            for item in payload.get("response", []):
                fixture_upsert(self.db, item)
                stats["fixtures"] = stats.get("fixtures", 0) + 1
            self.db.commit()
        return stats
