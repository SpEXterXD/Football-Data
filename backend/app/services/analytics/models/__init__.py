"""PredictionModel interface (spec §2.4): swappable behind one ABC.

V1 ships PoissonGoalModel; V2 adds Elo / logistic regression / LightGBM behind
the same interface, with ensemble weights chosen by backtesting — never guessed.
"""

from app.services.analytics.models.base import ModelFeatures, ModelPrediction, PredictionModel

__all__ = ["ModelFeatures", "ModelPrediction", "PredictionModel"]
