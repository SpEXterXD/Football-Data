"""Analytics services: form, insights, scores, comparisons, prediction."""

from app.services.analytics.comparison import PlayerComparisonService, TeamComparisonService
from app.services.analytics.insights import Insight, InsightService
from app.services.analytics.model_metrics import ModelMetricsService
from app.services.analytics.player_form import PlayerFormService
from app.services.analytics.player_rating import PlayerRatingService
from app.services.analytics.prediction import PredictionNotPossible, PredictionService
from app.services.analytics.team_form import TeamFormService
from app.services.analytics.team_strength import TeamStrengthService

__all__ = [
    "Insight",
    "InsightService",
    "ModelMetricsService",
    "PlayerComparisonService",
    "PlayerFormService",
    "PlayerRatingService",
    "PredictionNotPossible",
    "PredictionService",
    "TeamComparisonService",
    "TeamFormService",
    "TeamStrengthService",
]
