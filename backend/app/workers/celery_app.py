"""Celery worker app with embedded beat schedules (spec §14.1 V1 jobs).

Local Windows development requires `--pool=solo`; that flag is baked into the
compose command and documented in the README.
"""

from __future__ import annotations

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "football_intelligence",
    broker=settings.redis_url,
    backend=None,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    beat_schedule={},
)

if settings.worker_schedules_enabled:
    celery_app.conf.beat_schedule = {
        "sync-live-every-few-seconds": {
            "task": "app.workers.tasks.sync_live",
            "schedule": max(5.0, float(settings.sync_live_interval_seconds)),
        },
        "sync-fixtures-current-leagues": {
            "task": "app.workers.tasks.sync_fixtures_all",
            "schedule": max(60.0, float(settings.sync_fixtures_interval_seconds)),
        },
        "sync-standings-current-leagues": {
            "task": "app.workers.tasks.sync_standings_all",
            "schedule": max(300.0, float(settings.sync_standings_interval_seconds)),
        },
        "refresh-predictions-hourly": {
            "task": "app.workers.tasks.refresh_predictions",
            "schedule": 3600.0,
        },
        "compute-model-metrics-daily": {
            "task": "app.workers.tasks.compute_model_metrics",
            "schedule": 86400.0,
        },
        "prune-retention-daily": {
            "task": "app.workers.tasks.prune_retention",
            "schedule": 86400.0,
        },
    }
