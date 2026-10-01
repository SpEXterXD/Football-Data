"""Model track record integration: leakage guard, hand-computed scores, baseline, idempotency."""

import math
from datetime import UTC, datetime

from app.db.models import Fixture, League, ModelMetric, Prediction, Team
from app.db.session import SessionLocal
from app.services.analytics import ModelMetricsService
from app.services.analytics.config import BASELINE_MODEL_VERSION


def _mini_world(db) -> None:
    """Three finished fixtures; predictions for the last two, one of them leaked.

    Safe to run on top of `ingest_everything` (league/teams already exist there).
    """
    if db.get(League, 42) is None:
        db.add(League(id=42, name="Test League"))
    for team_id, name in ((101, "Alpha FC"), (102, "Beta United")):
        if db.get(Team, team_id) is None:
            db.add(Team(id=team_id, name=name))
    db.add(Fixture(id=601, league_id=42, season=2025, date_utc=datetime(2025, 8, 1, 15, 0, tzinfo=UTC),
                   status_short="FT", home_team_id=101, away_team_id=102, home_goals=1, away_goals=0))
    db.add(Fixture(id=602, league_id=42, season=2025, date_utc=datetime(2025, 8, 8, 15, 0, tzinfo=UTC),
                   status_short="FT", home_team_id=101, away_team_id=102, home_goals=2, away_goals=2))
    db.add(Fixture(id=603, league_id=42, season=2025, date_utc=datetime(2025, 8, 15, 15, 0, tzinfo=UTC),
                   status_short="FT", home_team_id=101, away_team_id=102, home_goals=0, away_goals=1))
    # scored pre-kickoff predictions for 602/603
    db.add(Prediction(fixture_id=602, model_version="poisson-v1", home_probability=0.5,
                      draw_probability=0.3, away_probability=0.2, expected_home_goals=1.5,
                      expected_away_goals=1.0, predicted_score="1-1",
                      generated_at=datetime(2025, 8, 2, 9, 0, tzinfo=UTC),
                      actual_result="draw", actual_home_goals=2, actual_away_goals=2))
    db.add(Prediction(fixture_id=603, model_version="poisson-v1", home_probability=0.2,
                      draw_probability=0.3, away_probability=0.5, expected_home_goals=0.9,
                      expected_away_goals=1.4, predicted_score="0-1",
                      generated_at=datetime(2025, 8, 10, 9, 0, tzinfo=UTC),
                      actual_result="away", actual_home_goals=0, actual_away_goals=1))
    # generated AFTER kickoff → leakage guard must exclude it
    db.add(Prediction(fixture_id=601, model_version="poisson-v1", home_probability=0.4,
                      draw_probability=0.3, away_probability=0.3,
                      generated_at=datetime(2025, 8, 1, 17, 0, tzinfo=UTC),
                      actual_result="home", actual_home_goals=1, actual_away_goals=0))
    db.commit()


def test_hand_computed_metrics_and_baseline(db_session):
    with SessionLocal() as db:
        _mini_world(db)

    report = ModelMetricsService(db_session).compute_league_metrics(42, 2025)

    model = report["models"]["poisson-v1"]
    assert model["sample_size"] == 2  # the leaked prediction for 601 is excluded
    assert abs(model["accuracy"] - 0.5) < 1e-9
    assert abs(model["log_loss"] - 0.9485599929) < 1e-6
    assert abs(model["brier"] - 0.58) < 1e-9
    assert model["window"] == {"start": "2025-08-08", "end": "2025-08-15"}

    baseline = report["models"][BASELINE_MODEL_VERSION]
    assert baseline["sample_size"] == 2
    # F2 priors (1 home win) → (0.5, 0.25, 0.25); F3 priors (1 home, 1 draw) → (0.4, 0.4, 0.2)
    assert abs(baseline["accuracy"] - 0.0) < 1e-9  # argmax is home for both, actuals are draw/away
    expected_baseline_log_loss = (-math.log(0.25) - math.log(0.2)) / 2  # 1.4978661
    assert abs(baseline["log_loss"] - expected_baseline_log_loss) < 1e-6
    assert abs(baseline["brier"] - 0.9175) < 1e-9


def test_baseline_probabilities_use_only_prior_fixtures(db_session):
    with SessionLocal() as db:
        _mini_world(db)
    service = ModelMetricsService(db_session)
    f1, f2, f3 = (db_session.get(Fixture, fid) for fid in (601, 602, 603))

    assert service.baseline_probabilities(f1) == (1 / 3, 1 / 3, 1 / 3)  # no history
    assert service.baseline_probabilities(f2) == (0.5, 0.25, 0.25)
    assert service.baseline_probabilities(f3) == (0.4, 0.4, 0.2)


def test_idempotent_rerun(db_session):
    with SessionLocal() as db:
        _mini_world(db)
    service = ModelMetricsService(db_session)
    first = service.compute_league_metrics(42, 2025)
    second = service.compute_league_metrics(42, 2025)

    assert first["models"]["poisson-v1"]["accuracy"] == second["models"]["poisson-v1"]["accuracy"]
    rows = db_session.query(ModelMetric).all()
    assert len(rows) == 6  # 2 model versions × 3 metrics, upserted in place
    for row in rows:
        assert row.sample_size == 2


def test_empty_state_never_zeros(db_session):
    with SessionLocal() as db:
        db.add(League(id=42, name="Test League"))
        db.commit()

    report = ModelMetricsService(db_session).compute_league_metrics(42, 2025)
    assert report["total"] == 0
    assert report["note"]
    model = report["models"]["poisson-v1"]
    assert model["sample_size"] == 0
    assert model["accuracy"] is None and model["log_loss"] is None and model["brier"] is None


def test_model_metrics_endpoint(client, fake_provider):
    from tests.integration.test_ingestion_roundtrip import ingest_everything

    ingest_everything(fake_provider)
    # no scored predictions yet → empty state
    empty = client.get("/api/v1/leagues/42/model-metrics?season=2025").json()
    assert empty["models"] == {}
    assert empty["total"] == 0
    assert empty["low_sample"] is True
    assert empty["banner"].startswith("Predictions are probabilistic")

    with SessionLocal() as db:
        _mini_world(db)
    ModelMetricsService(SessionLocal()).compute_league_metrics(42, 2025)

    payload = client.get("/api/v1/leagues/42/model-metrics?season=2025").json()
    assert abs(payload["models"]["poisson-v1"]["accuracy"]["value"] - 0.5) < 1e-6
    assert payload["models"]["poisson-v1"]["accuracy"]["sample_size"] == 2
    assert BASELINE_MODEL_VERSION in payload["models"]
    assert payload["low_sample"] is True  # 2 scored predictions < threshold
    assert payload["note"]

    missing = client.get("/api/v1/leagues/999/model-metrics?season=2025")
    assert missing.status_code == 404
