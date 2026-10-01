"""Sync-run audit context manager: every ingestion job records a `sync_runs` row."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.base import utcnow
from app.db.models import SyncRun

logger = get_logger(__name__)


@contextmanager
def track_sync(db: Session, job_name: str, params: dict[str, Any] | None = None) -> Iterator[dict[str, Any]]:
    run = SyncRun(job_name=job_name, params=params, status="running", started_at=utcnow())
    db.add(run)
    db.commit()
    stats: dict[str, Any] = {}
    try:
        yield stats
    except Exception as exc:
        run.status = "failed"
        run.error = str(exc)[:2000]
        run.finished_at = utcnow()
        db.commit()
        logger.error("Sync %s failed: %s", job_name, exc)
        raise
    else:
        run.status = "success"
        run.stats = stats
        run.finished_at = utcnow()
        db.commit()
        logger.info("Sync %s ok: %s", job_name, stats)
