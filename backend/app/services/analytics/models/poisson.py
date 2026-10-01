"""Poisson goal models (spec §2.4).

poisson-v1: λ_home = league_home_avg × home_attack × away_defense_weakness, λ_away
symmetric. Team strengths are shrunk toward the league mean (1.0) by the number
of matches behind them, so early-season or promoted teams lean to average with
a stated lower confidence.

poisson-v1.1: prefers venue-split attack/defense rates (home team's home split,
away team's away split) once those splits have enough sample, and applies the
Dixon-Coles low-score correction. Falls back to the overall rates whenever a
split lacks sample.

Both versions derive every market through the shared `derive_markets` function.
"""

from __future__ import annotations

import math
from collections.abc import Callable

from app.services.analytics.config import (
    CONFIDENCE_HIGH_MATCHES,
    CONFIDENCE_MEDIUM_MATCHES,
    DC_RHO,
    POISSON_MAX_GOALS,
    POISSON_SHRINKAGE_MATCHES,
    POISSON_SPLIT_MIN_MATCHES,
)
from app.services.analytics.models.base import ModelFeatures, ModelPrediction, PredictionModel

# A Dixon-Coles-style cell reweighter: receives the scoreline and its Poisson
# probability, returns the adjusted probability. The matrix is renormalized
# afterwards, so only relative weights matter.
MatrixCorrection = Callable[[int, int, float], float]


def _poisson_pmf(k: int, lam: float) -> float:
    if lam <= 0:
        return 1.0 if k == 0 else 0.0
    return math.exp(-lam) * lam**k / math.factorial(k)


def _shrink(strength: float, matches: int) -> float:
    """Pull a rate ratio toward 1.0 (league average) with `k` pseudo-matches."""
    k = POISSON_SHRINKAGE_MATCHES
    return (matches * strength + k * 1.0) / (matches + k)


def _shrink_split(
    split_ratio: float | None, split_matches: int, overall_ratio: float, overall_matches: int
) -> float:
    """Prefer the venue-split rate once it has enough sample; fall back to overall."""
    if split_ratio is None or split_matches < POISSON_SPLIT_MIN_MATCHES:
        return _shrink(overall_ratio, overall_matches)
    return _shrink(split_ratio, split_matches)


def dixon_coles_correction(lambda_home: float, lambda_away: float, rho: float) -> MatrixCorrection | None:
    """Classic Dixon-Coles low-score tau adjustment; None when rho is 0 (disabled).

    tau(0,0)=1-λμρ, tau(0,1)=1+λρ, tau(1,0)=1+μρ, tau(1,1)=1-ρ; all other cells
    pass through untouched. Guarded to never go negative; derive_markets
    renormalizes the matrix afterwards.
    """
    if rho == 0:
        return None

    def tau(i: int, j: int, p: float) -> float:
        if i == 0 and j == 0:
            factor = 1 - lambda_home * lambda_away * rho
        elif i == 0 and j == 1:
            factor = 1 + lambda_home * rho
        elif i == 1 and j == 0:
            factor = 1 + lambda_away * rho
        elif i == 1 and j == 1:
            factor = 1 - rho
        else:
            return p
        return p * max(0.0, factor)

    return tau


def derive_markets(
    lambda_home: float,
    lambda_away: float,
    correction: MatrixCorrection | None = None,
    max_goals: int = POISSON_MAX_GOALS,
) -> dict:
    """Derive all score-matrix markets from the two scoring intensities.

    Single source of truth shared by the models' predict() and the
    stored-prediction payload path (which re-derives from the rounded stored
    λ values) so the two can never drift. A Dixon-Coles-style correction plugs
    in through `correction` and automatically applies everywhere markets are
    derived. Returns full-precision floats.
    """
    p_home = [_poisson_pmf(i, lambda_home) for i in range(max_goals + 1)]
    p_away = [_poisson_pmf(j, lambda_away) for j in range(max_goals + 1)]

    home = draw = away = over25 = btts = 0.0
    top: list[tuple[int, int, float]] = []
    for i in range(max_goals + 1):
        for j in range(max_goals + 1):
            p = p_home[i] * p_away[j]
            if correction is not None:
                p = correction(i, j, p)
            top.append((i, j, p))
            if i > j:
                home += p
            elif i == j:
                draw += p
            else:
                away += p
            if i + j > 2:
                over25 += p
            if i > 0 and j > 0:
                btts += p

    total = home + draw + away
    top.sort(key=lambda t: t[2], reverse=True)
    return {
        "home": home / total,
        "draw": draw / total,
        "away": away / total,
        "over_2_5": over25 / total,
        "btts": btts / total,
        "most_likely_score": (top[0][0], top[0][1]),
        "top_scorelines": top[:5],
    }


class PoissonGoalModel(PredictionModel):
    version = "poisson-v1"

    def _lambdas(self, features: ModelFeatures) -> tuple[float, float]:
        home_attack = _shrink(features.home_attack, features.home_matches)
        away_attack = _shrink(features.away_attack, features.away_matches)
        home_defense = _shrink(features.home_defense, features.home_matches)
        away_defense = _shrink(features.away_defense, features.away_matches)
        lam_home = max(0.05, features.league_home_avg * home_attack * away_defense)
        lam_away = max(0.05, features.league_away_avg * away_attack * home_defense)
        return lam_home, lam_away

    def predict_proba(self, features: ModelFeatures) -> tuple[float, float, float]:
        prediction = self._matrix_prediction(features)
        return prediction.home_probability, prediction.draw_probability, prediction.away_probability

    def predict_scoreline(self, features: ModelFeatures) -> tuple[int, int]:
        prediction = self._matrix_prediction(features)
        return prediction.predicted_home_goals, prediction.predicted_away_goals

    def predict(self, features: ModelFeatures) -> ModelPrediction:
        return self._matrix_prediction(features)

    def confidence(self, features: ModelFeatures) -> str:
        sample = min(features.home_matches, features.away_matches)
        if sample >= CONFIDENCE_HIGH_MATCHES:
            return "high"
        if sample >= CONFIDENCE_MEDIUM_MATCHES:
            return "medium"
        return "low"

    # ------------------------------------------------------------------ core

    def matrix_correction(self, lambda_home: float, lambda_away: float) -> MatrixCorrection | None:
        """Per-cell reweighter; poisson-v1 ships the pure Poisson matrix (None)."""
        return None

    def _matrix_prediction(self, features: ModelFeatures) -> ModelPrediction:
        lam_home, lam_away = self._lambdas(features)
        markets = derive_markets(
            lam_home, lam_away, correction=self.matrix_correction(lam_home, lam_away)
        )
        # Values are stored/rounded by the persistence layer (Numeric columns);
        # the model keeps full precision so probabilities stay internally consistent.
        return ModelPrediction(
            home_probability=markets["home"],
            draw_probability=markets["draw"],
            away_probability=markets["away"],
            expected_home_goals=lam_home,
            expected_away_goals=lam_away,
            predicted_home_goals=markets["most_likely_score"][0],
            predicted_away_goals=markets["most_likely_score"][1],
            over_2_5=markets["over_2_5"],
            btts=markets["btts"],
            score_matrix_top=markets["top_scorelines"],
        )


class PoissonSplitGoalModel(PoissonGoalModel):
    """poisson-v1.1: venue-split features + Dixon-Coles low-score correction.

    Falls back to the overall rates whenever a split lacks sample (see
    `_shrink_split`), so promoted teams and early-season sides degrade
    gracefully instead of inventing rates.
    """

    version = "poisson-v1.1"

    def _lambdas(self, features: ModelFeatures) -> tuple[float, float]:
        home_attack = _shrink_split(
            features.home_attack_home, features.home_home_matches,
            features.home_attack, features.home_matches,
        )
        away_defense = _shrink_split(
            features.away_defense_away, features.away_away_matches,
            features.away_defense, features.away_matches,
        )
        away_attack = _shrink_split(
            features.away_attack_away, features.away_away_matches,
            features.away_attack, features.away_matches,
        )
        home_defense = _shrink_split(
            features.home_defense_home, features.home_home_matches,
            features.home_defense, features.home_matches,
        )
        lam_home = max(0.05, features.league_home_avg * home_attack * away_defense)
        lam_away = max(0.05, features.league_away_avg * away_attack * home_defense)
        return lam_home, lam_away

    def matrix_correction(self, lambda_home: float, lambda_away: float) -> MatrixCorrection | None:
        return dixon_coles_correction(lambda_home, lambda_away, DC_RHO)
