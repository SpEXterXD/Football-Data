"""Manual sync CLI for live mode.

Examples:
  python -m scripts.sync leagues --current
  python -m scripts.sync teams --league 39 --season 2026
  python -m scripts.sync fixtures --league 39 --season 2026
  python -m scripts.sync standings --league 39 --season 2026
  python -m scripts.sync fixture --id 1035001
  python -m scripts.sync live
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.session import SessionLocal
from app.services.ingestion import (
    FixtureDetailSyncService,
    FixtureSyncService,
    LeagueSyncService,
    ProviderPredictionSyncService,
    StandingsSyncService,
    TeamSyncService,
)
from app.services.provider_factory import make_provider

logger = get_logger("sync")


def main() -> None:
    configure_logging(get_settings().log_level)
    parser = argparse.ArgumentParser(description="Run an ingestion sync against API-Football")
    sub = parser.add_subparsers(dest="command", required=True)

    p_leagues = sub.add_parser("leagues")
    p_leagues.add_argument("--id", type=int, default=None)
    p_leagues.add_argument("--current", action="store_true")

    p_teams = sub.add_parser("teams")
    p_teams.add_argument("--league", type=int, required=True)
    p_teams.add_argument("--season", type=int, required=True)

    p_fixtures = sub.add_parser("fixtures")
    p_fixtures.add_argument("--league", type=int, required=True)
    p_fixtures.add_argument("--season", type=int, required=True)

    p_standings = sub.add_parser("standings")
    p_standings.add_argument("--league", type=int, required=True)
    p_standings.add_argument("--season", type=int, required=True)

    p_detail = sub.add_parser("fixture", help="Sync one fixture's events/lineups/statistics")
    p_detail.add_argument("--id", type=int, required=True)

    p_predictions = sub.add_parser("predictions", help="Generate our predictions + sync the external signal")
    p_predictions.add_argument("--league", type=int, required=True)
    p_predictions.add_argument("--season", type=int, required=True)

    p_metrics = sub.add_parser("metrics", help="Score stored predictions (accuracy/log-loss/Brier + baseline)")
    p_metrics.add_argument("--league", type=int, required=True)
    p_metrics.add_argument("--season", type=int, required=True)

    sub.add_parser("live", help="Poll live fixtures once")

    args = parser.parse_args()
    settings = get_settings()
    if settings.demo_mode:
        logger.warning("DEMO_MODE=true — syncs will read the local demo dataset, not the live API")

    provider = make_provider(settings)
    with SessionLocal() as db:
        if args.command == "leagues":
            filters = {}
            if args.id is not None:
                filters["id"] = args.id
            if args.current:
                filters["current"] = "true"
            stats = LeagueSyncService(db, provider).sync_all(**filters)
        elif args.command == "teams":
            stats = TeamSyncService(db, provider).sync_league_season(args.league, args.season)
        elif args.command == "fixtures":
            stats = FixtureSyncService(db, provider).sync_season(args.league, args.season)
        elif args.command == "standings":
            stats = StandingsSyncService(db, provider).sync_league_season(args.league, args.season)
        elif args.command == "fixture":
            stats = FixtureDetailSyncService(db, provider).sync(args.id)
        elif args.command == "predictions":
            from app.services.analytics import PredictionService

            stats = PredictionService(db).refresh_league(args.league, args.season)
            stats["external"] = ProviderPredictionSyncService(db, provider).sync_upcoming(
                args.league, args.season
            )
        elif args.command == "metrics":
            from app.services.analytics import ModelMetricsService

            stats = ModelMetricsService(db).compute_league_metrics(args.league, args.season)
        elif args.command == "live":
            stats = FixtureSyncService(db, provider).sync_live()
        else:  # pragma: no cover
            parser.error(f"unknown command {args.command}")
    logger.info("Done: %s", stats)


if __name__ == "__main__":
    main()
