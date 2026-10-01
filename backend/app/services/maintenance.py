"""Operational retention pruning — bounded table growth for audit tables.

No scoring math here. `prediction_runs` keeps the latest run per fixture (so the
inputs-hash skip in PredictionService keeps working) plus everything newer than
the retention window; `sync_runs` are pruned purely by age.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.base import utcnow
from app.db.models import PredictionRun, SyncRun


def _naive_utc(value: datetime | None) -> datetime | None:
    """Normalize aware/naive datetimes (sqlite stores naive) for safe comparison."""
    return value.replace(tzinfo=None) if value is not None else None


class RetentionService:
    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()

    def prune_prediction_runs(self) -> dict:
        cutoff = _naive_utc(utcnow()) - timedelta(days=self.settings.prediction_runs_retention_days)
        runs = self.db.query(PredictionRun).order_by(PredictionRun.id.desc()).all()

        latest_per_fixture: dict[int, int] = {}
        for run in runs:
            fixture_id = (run.params or {}).get("fixture_id")
            if isinstance(fixture_id, int):
                latest_per_fixture.setdefault(fixture_id, run.id)
        keep_ids = set(latest_per_fixture.values())

        deletable = [
            run
            for run in runs
            if run.id not in keep_ids
            and _naive_utc(run.started_at) is not None
            and _naive_utc(run.started_at) < cutoff  # type: ignore[operator]
        ]
        for run in deletable:
            self.db.delete(run)
        self.db.commit()
        return {"deleted": len(deletable), "kept_latest_per_fixture": len(latest_per_fixture)}

    def prune_sync_runs(self) -> dict:
        cutoff = _naive_utc(utcnow()) - timedelta(days=self.settings.sync_runs_retention_days)
        runs = self.db.query(SyncRun).filter(SyncRun.started_at.isnot(None)).all()
        deletable = [run for run in runs if _naive_utc(run.started_at) < cutoff]  # type: ignore[operator]
        for run in deletable:
            self.db.delete(run)
        self.db.commit()
        return {"deleted": len(deletable)}
