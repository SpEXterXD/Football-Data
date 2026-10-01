"""Scheduled ingestion tasks (spec §14.1). All idempotent; all audit via sync_runs."""

from __future__ import annotations

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.services.analytics import ModelMetricsService, PredictionService
from app.services.ingestion import (
    FixtureSyncService,
    LeagueSyncService,
    ProviderPredictionSyncService,
    StandingsSyncService,
    TeamSyncService,
)
from app.services.provider_factory import make_provider
from app.workers.celery_app import celery_app

logger = get_logger("worker")


def _session():
    return SessionLocal()


@celery_app.task(name="app.workers.tasks.sync_leagues", ignore_result=True)
def sync_leagues() -> dict:
    with _session() as db:
        return LeagueSyncService(db, make_provider()).sync_all(current="true")


@celery_app.task(name="app.workers.tasks.sync_teams_all", ignore_result=True)
def sync_teams_all() -> dict:
    settings = get_settings()
    provider = make_provider()
    stats: dict = {}
    with _session() as db:
        for league_id in settings.target_league_ids:
            stats[str(league_id)] = TeamSyncService(db, provider).sync_league_season(
                league_id, settings.target_season
            )
    return stats


@celery_app.task(name="app.workers.tasks.sync_fixtures_all", ignore_result=True)
def sync_fixtures_all() -> dict:
    settings = get_settings()
    provider = make_provider()
    stats: dict = {}
    with _session() as db:
        for league_id in settings.target_league_ids:
            stats[str(league_id)] = FixtureSyncService(db, provider).sync_season(
                league_id, settings.target_season
            )
    return stats


@celery_app.task(name="app.workers.tasks.sync_standings_all", ignore_result=True)
def sync_standings_all() -> dict:
    settings = get_settings()
    provider = make_provider()
    stats: dict = {}
    with _session() as db:
        for league_id in settings.target_league_ids:
            stats[str(league_id)] = StandingsSyncService(db, provider).sync_league_season(
                league_id, settings.target_season
            )
    return stats


@celery_app.task(name="app.workers.tasks.sync_live", ignore_result=True)
def sync_live() -> dict:
    """Runs every few seconds; exits immediately when nothing is live upstream.

    Per-fixture detail refresh for live matches (events/statistics) lands with
    Phase 3's match center; this task keeps fixture rows/status fresh.
    """
    with _session() as db:
        stats = FixtureSyncService(db, make_provider()).sync_live()
    if stats.get("fixtures"):
        logger.info("Live sync: %s fixtures refreshed", stats["fixtures"])
    return stats


@celery_app.task(name="app.workers.tasks.refresh_predictions", ignore_result=True)
def refresh_predictions() -> dict:
    """Generate Poisson predictions for upcoming fixtures + refresh the external signal.

    Scheduled hourly (and after fixture syncs in live operation). Provider calls
    happen here — never in read endpoints (quota-protection boundary).
    """
    settings = get_settings()
    stats: dict = {}
    with _session() as db:
        provider = make_provider()
        service = PredictionService(db)
        for league_id in settings.target_league_ids:
            stats[str(league_id)] = service.refresh_league(league_id, settings.target_season)
            external = ProviderPredictionSyncService(db, provider).sync_upcoming(
                league_id, settings.target_season
            )
            stats[f"{league_id}-external"] = external
        backfilled = service.backfill_results()
    stats["backfilled_results"] = backfilled
    return stats


@celery_app.task(name="app.workers.tasks.compute_model_metrics", ignore_result=True)
def compute_model_metrics() -> dict:
    """Daily track-record scoring of the stored predictions (plus the naive baseline)."""
    settings = get_settings()
    stats: dict = {}
    with _session() as db:
        service = ModelMetricsService(db)
        for league_id in settings.target_league_ids:
            report = service.compute_league_metrics(league_id, settings.target_season)
            stats[str(league_id)] = report["total"]
    return stats


@celery_app.task(name="app.workers.tasks.prune_retention", ignore_result=True)
def prune_retention() -> dict:
    """Daily retention pruning of the prediction_runs and sync_runs audit tables."""
    from app.services.maintenance import RetentionService

    with _session() as db:
        service = RetentionService(db)
        return {
            "prediction_runs": service.prune_prediction_runs(),
            "sync_runs": service.prune_sync_runs(),
        }
