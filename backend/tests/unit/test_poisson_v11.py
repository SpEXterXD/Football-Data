"""poisson-v1.1: venue-split features, Dixon-Coles correction, fallbacks."""

import math

from app.services.analytics.config import DC_RHO, POISSON_SPLIT_MIN_MATCHES
from app.services.analytics.models import make_prediction_model
from app.services.analytics.models.base import ModelFeatures
from app.services.analytics.models.poisson import PoissonGoalModel, PoissonSplitGoalModel


def _split_features(**overrides) -> ModelFeatures:
    values = dict(
        home_team_id=1,
        away_team_id=2,
        home_attack=1.5,
        home_defense=0.8,
        away_attack=0.9,
        away_defense=1.2,
        league_home_avg=1.4,
        league_away_avg=1.0,
        home_matches=10,
        away_matches=10,
        home_attack_home=1.8,
        home_defense_home=0.7,
        home_home_matches=6,
        away_attack_away=0.7,
        away_defense_away=1.4,
        away_away_matches=6,
    )
    values.update(overrides)
    return ModelFeatures(**values)


def test_registry_resolves_both_versions():
    assert make_prediction_model().version == "poisson-v1"  # default unchanged
    assert make_prediction_model("poisson-v1").version == "poisson-v1"
    assert make_prediction_model("poisson-v1.1").version == "poisson-v1.1"
    try:
        make_prediction_model("poisson-v9")
    except ValueError:
        pass
    else:
        raise AssertionError("unknown version must raise")


def test_v11_probabilities_sum_to_one():
    model = make_prediction_model("poisson-v1.1")
    h, d, a = model.predict_proba(_split_features())
    assert math.isclose(h + d + a, 1.0, abs_tol=1e-6)


def test_v11_uses_split_rates_when_sample_allows():
    model = PoissonSplitGoalModel()
    with_splits = model._lambdas(_split_features())
    # home team attacks better at home (1.8 vs 1.5 overall) and the away team
    # defends worse away (1.4 vs 1.2) → λ_home is higher than poisson-v1's
    baseline = PoissonGoalModel()._lambdas(_split_features())
    assert with_splits[0] > baseline[0]


def test_v11_falls_back_to_overall_without_split_sample():
    model = PoissonSplitGoalModel()
    # no split sample at all → identical to poisson-v1 lambdas
    no_split = model._lambdas(
        _split_features(home_attack_home=None, home_defense_home=None, home_home_matches=0,
                        away_attack_away=None, away_defense_away=None, away_away_matches=0)
    )
    baseline = PoissonGoalModel()._lambdas(_split_features())
    assert no_split == baseline

    # splits exist but below the minimum sample threshold → still overall
    below_threshold = model._lambdas(
        _split_features(home_home_matches=POISSON_SPLIT_MIN_MATCHES - 1,
                        away_away_matches=POISSON_SPLIT_MIN_MATCHES - 1)
    )
    assert below_threshold == baseline


def test_dixon_coles_correction_only_touches_low_scores():
    lam_home, lam_away = 1.4, 1.1
    correction = PoissonSplitGoalModel().matrix_correction(lam_home, lam_away)
    assert correction is not None  # DC_RHO is non-zero in config

    # tau is the identity outside the four low-score cells
    assert correction(2, 2, 0.05) == 0.05
    assert correction(3, 0, 0.02) == 0.02
    # low-score cells are reweighted by the classic tau factors
    assert correction(0, 0, 0.1) == 0.1 * (1 - lam_home * lam_away * DC_RHO)
    assert correction(1, 1, 0.1) == 0.1 * (1 - DC_RHO)


def test_dixon_coles_raises_draw_share_when_rho_negative():
    from app.services.analytics.models.poisson import derive_markets

    lam_home, lam_away = 1.3, 1.2
    plain = derive_markets(lam_home, lam_away)
    correction = PoissonSplitGoalModel().matrix_correction(lam_home, lam_away)
    corrected = derive_markets(lam_home, lam_away, correction=correction)
    assert math.isclose(corrected["home"] + corrected["draw"] + corrected["away"], 1.0, abs_tol=1e-9)
    # rho < 0 boosts 0-0 and 1-1 relative to pure Poisson
    assert corrected["draw"] > plain["draw"]


def test_v11_confidence_uses_overall_sample():
    model = make_prediction_model("poisson-v1.1")
    assert model.confidence(_split_features(home_matches=15, away_matches=15)) == "high"
    assert model.confidence(_split_features(home_matches=15, away_matches=2)) == "low"
