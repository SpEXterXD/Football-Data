"""Provider (API-Football) predictions sync — worker-side only.

Stores the raw `/predictions` payload per fixture so read endpoints can show it
as a clearly-labelled "External signal" without ever calling the provider at
request time. Our own Poisson output lives in `predictions` and is never mixed
with this data.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.models import Fixture, ProviderPrediction
from app.services.api_football.client import FootballDataProvider
from app.services.ingestion.sync_run import track_sync


class ProviderPredictionSyncService:
    def __init__(self, db: Session, provider: FootballDataProvider) -> None:
        self.db = db
        self.provider = provider

    def sync_fixture(self, fixture_id: int) -> dict[str, int]:
        with track_sync(self.db, "sync_provider_predictions", params={"fixture": fixture_id}) as stats:
            stats["stored"] = 0
            stats["missing"] = 0
            payload = self.provider.get_predictions(fixture_id)
            items = payload.get("response", []) if isinstance(payload, dict) else []
            if not items:
                stats["missing"] = 1
                return stats
            row = (
                self.db.query(ProviderPrediction)
                .filter(ProviderPrediction.fixture_id == fixture_id)
                .one_or_none()
            )
            if row is None:
                row = ProviderPrediction(fixture_id=fixture_id, payload=items[0])
                self.db.add(row)
            else:
                row.payload = items[0]
            stats["stored"] = 1
            self.db.commit()
        return stats

    def sync_upcoming(self, league_id: int, season: int, limit: int = 20) -> dict[str, int]:
        """Fetch provider predictions for the next not-started fixtures (1 call each)."""
        from app.core.logging import get_logger

        logger = get_logger(__name__)
        fixture_ids = [
            fid
            for (fid,) in self.db.query(Fixture.id)
            .filter(
                Fixture.league_id == league_id,
                Fixture.season == season,
                Fixture.status_short == "NS",
            )
            .order_by(Fixture.date_utc.asc())
            .limit(limit)
            .all()
        ]
        totals: dict[str, int] = {"stored": 0, "missing": 0, "errors": 0}
        for fixture_id in fixture_ids:
            try:
                stats = self.sync_fixture(fixture_id)
                totals["stored"] += stats["stored"]
                totals["missing"] += stats["missing"]
            except Exception as exc:  # noqa: BLE001 — one bad fixture must not stop the sweep
                totals["errors"] += 1
                logger.warning("Provider predictions sync failed for fixture %s: %s", fixture_id, exc)
                self.db.rollback()
        return totals
