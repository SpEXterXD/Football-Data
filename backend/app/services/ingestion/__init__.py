"""Ingestion package: coverage-aware sync services over any FootballDataProvider."""

from app.services.ingestion.coverage import coverage_allows, is_live_status
from app.services.ingestion.fixture_detail_sync import FixtureDetailSyncService
from app.services.ingestion.fixture_sync import FixtureSyncService
from app.services.ingestion.injuries_sync import InjuriesSyncService
from app.services.ingestion.league_sync import LeagueSyncService
from app.services.ingestion.players_sync import PlayersSyncService
from app.services.ingestion.provider_predictions_sync import ProviderPredictionSyncService
from app.services.ingestion.standings_sync import StandingsSyncService
from app.services.ingestion.team_sync import TeamSyncService

__all__ = [
    "FixtureDetailSyncService",
    "FixtureSyncService",
    "InjuriesSyncService",
    "LeagueSyncService",
    "PlayersSyncService",
    "ProviderPredictionSyncService",
    "StandingsSyncService",
    "TeamSyncService",
    "coverage_allows",
    "is_live_status",
]
