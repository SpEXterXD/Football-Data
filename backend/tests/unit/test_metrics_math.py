"""Hand-computed metric math for the model track record (model-metrics-v1)."""

import math

import pytest

from app.services.analytics.config import BASELINE_SMOOTHING_ALPHA, LOG_LOSS_CLIP
from app.services.analytics.model_metrics import accuracy, baseline_frequencies, brier, log_loss

# tiny scoring set: F2 (actual draw, model leans home), F3 (actual away, model leans away)
PROBS = [(0.5, 0.3, 0.2), (0.2, 0.3, 0.5)]
OUTCOMES = ["draw", "away"]


def test_accuracy_hand_computed():
    assert accuracy(PROBS, OUTCOMES) == 0.5  # F2 argmax=home (wrong), F3 argmax=away (right)


def test_log_loss_hand_computed():
    expected = (-math.log(0.3) - math.log(0.5)) / 2
    assert abs(log_loss(PROBS, OUTCOMES) - expected) < 1e-12
    assert abs(expected - 0.948560) < 1e-6


def test_brier_hand_computed():
    # F2: .5²+.7²+.2² = 0.78; F3: .2²+.3²+.5² = 0.38 → mean 0.58
    assert abs(brier(PROBS, OUTCOMES) - 0.58) < 1e-12


def test_log_loss_clips_zero_probability():
    assert log_loss([(0.0, 0.5, 0.5)], ["home"]) == -math.log(LOG_LOSS_CLIP)


def test_empty_inputs_rejected():
    for fn in (accuracy, log_loss, brier):
        with pytest.raises(ValueError):
            fn([], [])


def test_baseline_frequencies_laplace_smoothed():
    assert BASELINE_SMOOTHING_ALPHA == 1.0
    # one finished match (home win) → (1+1, 0+1, 0+1) / (1+3)
    assert baseline_frequencies((1, 0, 0)) == (0.5, 0.25, 0.25)
    # no history → uniform
    assert baseline_frequencies((0, 0, 0)) == (1 / 3, 1 / 3, 1 / 3)
