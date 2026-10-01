"""PredictionModel interface (spec §2.4): swappable behind one ABC.

V1 ships PoissonGoalModel (poisson-v1) and PoissonSplitGoalModel
(poisson-v1.1: venue splits + Dixon-Coles); V2 adds Elo / logistic regression /
LightGBM behind the same interface, with ensemble weights chosen by
backtesting — never guessed.
"""

from app.services.analytics.config import DEFAULT_PREDICTION_MODEL_VERSION
from app.services.analytics.models.base import ModelFeatures, ModelPrediction, PredictionModel
from app.services.analytics.models.poisson import PoissonGoalModel, PoissonSplitGoalModel

_MODEL_REGISTRY: dict[str, type[PredictionModel]] = {
    PoissonGoalModel.version: PoissonGoalModel,
    PoissonSplitGoalModel.version: PoissonSplitGoalModel,
}


def make_prediction_model(version: str | None = None) -> PredictionModel:
    resolved = version or DEFAULT_PREDICTION_MODEL_VERSION
    try:
        return _MODEL_REGISTRY[resolved]()
    except KeyError as exc:
        raise ValueError(f"Unknown prediction model version: {resolved}") from exc


__all__ = [
    "ModelFeatures",
    "ModelPrediction",
    "PredictionModel",
    "PoissonGoalModel",
    "PoissonSplitGoalModel",
    "make_prediction_model",
]
