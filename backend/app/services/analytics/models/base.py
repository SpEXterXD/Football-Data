"""PredictionModel ABC: fit-free V1 contract (features are computed by the caller).

The contract follows docs/ANALYTICS.md §3: `version`, `predict_proba` and
`predict_scoreline`. Concrete models receive a `ModelFeatures` dataclass built
exclusively from our own database — never the provider's prediction endpoint.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(frozen=True)
class ModelFeatures:
    """Inputs for one fixture, league-normalized by the caller (PredictionService).

    The home/away split rates are optional: poisson-v1 ignores them, poisson-v1.1
    prefers them (with its own sample thresholds) and falls back to the overall
    rates when a split lacks sample.
    """

    home_team_id: int
    away_team_id: int
    home_attack: float = 1.0  # goals-for rate vs league average (1.0 = average)
    home_defense: float = 1.0  # goals-against rate vs league average (1.0 = average)
    away_attack: float = 1.0
    away_defense: float = 1.0
    league_home_avg: float = 1.35  # league-average goals per game scored by the home side
    league_away_avg: float = 1.10
    home_matches: int = 0  # sample behind the home team's rates (confidence + audit)
    away_matches: int = 0
    # home team's home-split rates, away team's away-split rates (None = no sample)
    home_attack_home: float | None = None
    home_defense_home: float | None = None
    home_home_matches: int = 0
    away_attack_away: float | None = None
    away_defense_away: float | None = None
    away_away_matches: int = 0


@dataclass(frozen=True)
class ModelPrediction:
    home_probability: float
    draw_probability: float
    away_probability: float
    expected_home_goals: float
    expected_away_goals: float
    predicted_home_goals: int
    predicted_away_goals: int
    over_2_5: float
    btts: float
    score_matrix_top: list[tuple[int, int, float]] = field(default_factory=list)


class PredictionModel(ABC):
    version: str = "abstract"

    @abstractmethod
    def predict_proba(self, features: ModelFeatures) -> tuple[float, float, float]:
        """(home, draw, away) probabilities summing to ~1."""

    @abstractmethod
    def predict_scoreline(self, features: ModelFeatures) -> tuple[int, int]:
        """Most likely final score."""

    @abstractmethod
    def predict(self, features: ModelFeatures) -> ModelPrediction:
        """Full prediction payload."""
