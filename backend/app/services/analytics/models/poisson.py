"""Poisson goal model (spec §2.4, poisson-v1).

λ_home = league_home_avg × home_attack × away_defense_weakness, λ_away
symmetric. Team strengths are shrunk toward the league mean (1.0) by the number
of matches behind them, so early-season or promoted teams lean to average with
a stated lower confidence. The score matrix P(i,j) = Poisson(i;λ_h)·Poisson(j;λ_a)
over 0..N goals yields 1X2 probabilities, the most likely scoreline, over/under
2.5 and BTTS. Dixon-Coles low-score adjustment is reserved for V2.
"""

from __future__ import annotations

import math

from app.services.analytics.config import (
    CONFIDENCE_HIGH_MATCHES,
    CONFIDENCE_MEDIUM_MATCHES,
    POISSON_MAX_GOALS,
    POISSON_SHRINKAGE_MATCHES,
)
from app.services.analytics.models.base import ModelFeatures, ModelPrediction, PredictionModel


def _poisson_pmf(k: int, lam: float) -> float:
    if lam <= 0:
        return 1.0 if k == 0 else 0.0
    return math.exp(-lam) * lam**k / math.factorial(k)


def _shrink(strength: float, matches: int) -> float:
    """Pull a rate ratio toward 1.0 (league average) with `k` pseudo-matches."""
    k = POISSON_SHRINKAGE_MATCHES
    return (matches * strength + k * 1.0) / (matches + k)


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

    def _matrix_prediction(self, features: ModelFeatures) -> ModelPrediction:
        lam_home, lam_away = self._lambdas(features)
        n = POISSON_MAX_GOALS
        p_home = [_poisson_pmf(i, lam_home) for i in range(n + 1)]
        p_away = [_poisson_pmf(j, lam_away) for j in range(n + 1)]

        home = draw = away = over25 = btts = 0.0
        top: list[tuple[int, int, float]] = []
        for i in range(n + 1):
            for j in range(n + 1):
                p = p_home[i] * p_away[j]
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
        # Values are stored/rounded by the persistence layer (Numeric columns);
        # the model keeps full precision so probabilities stay internally consistent.
        return ModelPrediction(
            home_probability=home / total,
            draw_probability=draw / total,
            away_probability=away / total,
            expected_home_goals=lam_home,
            expected_away_goals=lam_away,
            predicted_home_goals=top[0][0],
            predicted_away_goals=top[0][1],
            over_2_5=over25 / total,
            btts=btts / total,
            score_matrix_top=top[:5],
        )
