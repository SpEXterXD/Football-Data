"""All models — importing this package registers every table on Base.metadata."""

from app.db.models.analytics import (
    AnalyticsReport,
    EloRating,
    ModelMetric,
    PlayerFeature,
    Prediction,
    PredictionRun,
    ProviderPrediction,
    SimulationResult,
    SimulationRun,
    TeamFeature,
)
from app.db.models.core_entities import Coach, League, Player, Season, Team, Venue
from app.db.models.fixtures import (
    Fixture,
    FixtureEvent,
    FixtureLineup,
    FixtureLineupPlayer,
    FixturePlayerStatistic,
    FixtureStatistic,
)
from app.db.models.platform import Favorite, SyncRun, User
from app.db.models.season_stats import (
    HeadToHead,
    Injury,
    PlayerSeasonStatistic,
    Standing,
    TeamSeasonStatistic,
    Transfer,
)

__all__ = [
    "AnalyticsReport",
    "Coach",
    "EloRating",
    "Favorite",
    "Fixture",
    "FixtureEvent",
    "FixtureLineup",
    "FixtureLineupPlayer",
    "FixturePlayerStatistic",
    "FixtureStatistic",
    "HeadToHead",
    "Injury",
    "League",
    "ModelMetric",
    "Player",
    "PlayerFeature",
    "PlayerSeasonStatistic",
    "Prediction",
    "PredictionRun",
    "ProviderPrediction",
    "Season",
    "SimulationResult",
    "SimulationRun",
    "Standing",
    "SyncRun",
    "Team",
    "TeamFeature",
    "TeamSeasonStatistic",
    "Transfer",
    "User",
    "Venue",
]
