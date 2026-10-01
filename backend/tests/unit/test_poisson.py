"""Poisson goal model math: probabilities, shrinkage, confidence."""

import math

from app.services.analytics.models import ModelFeatures
from app.services.analytics.models.poisson import PoissonGoalModel


def test_probabilities_sum_to_one():
    model = PoissonGoalModel()
    features = ModelFeatures(
        home_team_id=1,
        away_team_id=2,
        home_attack=1.4,
        home_defense=0.8,
        away_attack=0.9,
        away_defense=1.2,
        home_matches=10,
        away_matches=10,
    )
    h, d, a = model.predict_proba(features)
    assert math.isclose(h + d + a, 1.0, abs_tol=1e-6)
    assert 0 <= h <= 1 and 0 <= d <= 1 and 0 <= a <= 1


def test_home_advantage_and_attack_raise_home_win_probability():
    model = PoissonGoalModel()
    strong_home = ModelFeatures(
        home_team_id=1, away_team_id=2, home_attack=2.0, home_defense=0.7,
        away_attack=0.8, away_defense=1.3, home_matches=20, away_matches=20,
    )
    weak_home = ModelFeatures(
        home_team_id=1, away_team_id=2, home_attack=0.7, home_defense=1.3,
        away_attack=1.4, away_defense=0.8, home_matches=20, away_matches=20,
    )
    assert model.predict_proba(strong_home)[0] > model.predict_proba(weak_home)[0]
    prediction = model.predict(strong_home)
    assert prediction.expected_home_goals > prediction.expected_away_goals


def test_average_teams_with_no_sample_predict_league_baseline():
    model = PoissonGoalModel()
    features = ModelFeatures(home_team_id=1, away_team_id=2)  # 0 matches → fully shrunk
    h, d, a = model.predict_proba(features)
    prediction = model.predict(features)
    assert math.isclose(h + d + a, 1.0, abs_tol=1e-6)
    # fully shrunk strengths → λ equals the league averages
    assert math.isclose(prediction.expected_home_goals, features.league_home_avg, abs_tol=1e-3)
    assert math.isclose(prediction.expected_away_goals, features.league_away_avg, abs_tol=1e-3)


def test_shrinkage_pulls_weak_samples_toward_league_mean():
    model = PoissonGoalModel()
    few_matches = ModelFeatures(
        home_team_id=1, away_team_id=2, home_attack=3.0, home_defense=0.5,
        away_attack=0.5, away_defense=3.0, home_matches=1, away_matches=1,
    )
    many_matches = ModelFeatures(
        home_team_id=1, away_team_id=2, home_attack=3.0, home_defense=0.5,
        away_attack=0.5, away_defense=3.0, home_matches=30, away_matches=30,
    )
    lam_few = model._lambdas(few_matches)
    lam_many = model._lambdas(many_matches)
    # with 1 match the extreme rates are pulled toward 1.0 → λ closer to the baseline
    assert abs(lam_few[0] - 1.35) < abs(lam_many[0] - 1.35)


def test_scoreline_is_top_of_the_matrix():
    model = PoissonGoalModel()
    features = ModelFeatures(
        home_team_id=1, away_team_id=2, home_attack=2.0, home_defense=0.6,
        away_attack=0.7, away_defense=1.4, home_matches=20, away_matches=20,
    )
    home_goals, away_goals = model.predict_scoreline(features)
    prediction = model.predict(features)
    assert (prediction.predicted_home_goals, prediction.predicted_away_goals) == (home_goals, away_goals)
    assert prediction.score_matrix_top[0][:2] == (home_goals, away_goals)
    assert prediction.over_2_5 > 0
    assert prediction.btts >= 0


def test_confidence_reflects_sample_size():
    model = PoissonGoalModel()
    assert model.confidence(ModelFeatures(home_team_id=1, away_team_id=2, home_matches=20, away_matches=20)) == "high"
    assert model.confidence(ModelFeatures(home_team_id=1, away_team_id=2, home_matches=8, away_matches=8)) == "medium"
    assert model.confidence(ModelFeatures(home_team_id=1, away_team_id=2, home_matches=2, away_matches=20)) == "low"


def test_derive_markets_matches_predict_exactly():
    """derive_markets is the single source both predict() and the stored-payload path share."""
    from app.services.analytics.models.poisson import derive_markets

    model = PoissonGoalModel()
    features = ModelFeatures(
        home_team_id=1, away_team_id=2, home_attack=1.6, home_defense=0.8,
        away_attack=1.1, away_defense=0.9, home_matches=12, away_matches=12,
    )
    prediction = model.predict(features)
    markets = derive_markets(prediction.expected_home_goals, prediction.expected_away_goals)

    assert math.isclose(markets["home"], prediction.home_probability, abs_tol=1e-9)
    assert math.isclose(markets["draw"], prediction.draw_probability, abs_tol=1e-9)
    assert math.isclose(markets["away"], prediction.away_probability, abs_tol=1e-9)
    assert math.isclose(markets["over_2_5"], prediction.over_2_5, abs_tol=1e-9)
    assert math.isclose(markets["btts"], prediction.btts, abs_tol=1e-9)
    assert markets["most_likely_score"] == (prediction.predicted_home_goals, prediction.predicted_away_goals)


def test_derive_markets_from_rounded_lambdas_stays_close():
    """Stored λ values are Numeric(6,3); re-derived markets sit within ~1e-3 of predict()."""
    from app.services.analytics.models.poisson import derive_markets

    model = PoissonGoalModel()
    features = ModelFeatures(
        home_team_id=1, away_team_id=2, home_attack=1.6, home_defense=0.8,
        away_attack=1.1, away_defense=0.9, home_matches=12, away_matches=12,
    )
    prediction = model.predict(features)
    # simulate Numeric(6,3) storage rounding
    lam_home = round(prediction.expected_home_goals, 3)
    lam_away = round(prediction.expected_away_goals, 3)
    markets = derive_markets(lam_home, lam_away)
    assert abs(markets["over_2_5"] - prediction.over_2_5) < 0.005
    assert abs(markets["btts"] - prediction.btts) < 0.005


def test_derive_markets_correction_reweights_and_renormalizes():
    """A Dixon-Coles-style correction changes relative weights; the matrix stays a distribution."""
    from app.services.analytics.models.poisson import derive_markets

    lam_home, lam_away = 1.4, 1.1
    plain = derive_markets(lam_home, lam_away)

    def boost_draws(i: int, j: int, p: float) -> float:
        return p * 1.5 if i == j else p

    corrected = derive_markets(lam_home, lam_away, correction=boost_draws)
    assert math.isclose(corrected["home"] + corrected["draw"] + corrected["away"], 1.0, abs_tol=1e-9)
    assert corrected["draw"] > plain["draw"]
    assert corrected["over_2_5"] < plain["over_2_5"]
