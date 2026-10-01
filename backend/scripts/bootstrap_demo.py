"""Bootstrap demo data into an empty database.

Runs automatically at backend startup when DEMO_MODE=true and the DB is empty;
also callable as `python -m scripts.bootstrap_demo`. Uses the same sync services
as live mode against the DemoApiClient — zero API-Football calls.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.models import Fixture, League
from app.db.session import SessionLocal
from app.services.ingestion import (
    FixtureDetailSyncService,
    FixtureSyncService,
    InjuriesSyncService,
    LeagueSyncService,
    PlayersSyncService,
    ProviderPredictionSyncService,
    StandingsSyncService,
    TeamSyncService,
)
from app.services.provider_factory import make_provider

logger = get_logger("bootstrap_demo")


def bootstrap_demo_if_needed() -> bool:
    settings = get_settings()
    if not settings.demo_mode:
        return False
    with SessionLocal() as db:
        if db.query(League).count() > 0:
            logger.info("Database already populated — skipping demo bootstrap")
            return False

    provider = make_provider(settings)
    logger.info("Empty database + demo mode — ingesting the demo dataset")
    with SessionLocal() as db:
        LeagueSyncService(db, provider).sync_all()
        for league_id in settings.target_league_ids:
            TeamSyncService(db, provider).sync_league_season(league_id, settings.target_season)
            FixtureSyncService(db, provider).sync_season(league_id, settings.target_season)
            StandingsSyncService(db, provider).sync_league_season(league_id, settings.target_season)
            # Detail + player stats for every stored fixture (demo dataset is local and fast).
            fixture_ids = [
                fid
                for (fid,) in db.query(Fixture.id)
                .filter(Fixture.league_id == league_id)
                .all()
            ]
            detail = FixtureDetailSyncService(db, provider)
            for fixture_id in fixture_ids:
                try:
                    detail.sync(fixture_id)
                except LookupError:
                    continue
            team_ids = {
                tid
                for (tid,) in db.query(Fixture.home_team_id)
                .filter(Fixture.league_id == league_id, Fixture.home_team_id.isnot(None))
                .all()
            } | {
                tid
                for (tid,) in db.query(Fixture.away_team_id)
                .filter(Fixture.league_id == league_id, Fixture.away_team_id.isnot(None))
                .all()
            }
            players = PlayersSyncService(db, provider)
            for team_id in sorted(team_ids):
                players.sync_team_season(team_id, settings.target_season, league_id)
            InjuriesSyncService(db, provider).sync_league_season(league_id, settings.target_season)
            # External-signal payloads + our own Poisson predictions for upcoming
            # fixtures (all local demo files, zero cost).
            ProviderPredictionSyncService(db, provider).sync_upcoming(
                league_id, settings.target_season
            )
            from app.services.analytics import PredictionService

            PredictionService(db).refresh_league(league_id, settings.target_season)
    logger.info("Demo bootstrap complete")
    return True


if __name__ == "__main__":
    configure_logging(get_settings().log_level)
    bootstrap_demo_if_needed()
