"""Worker task tests: refresh_predictions (Poisson generation + external sync + backfill)."""

from app.core.config import Settings
from app.db.models import Fixture, Prediction, PredictionRun, ProviderPrediction
from app.db.session import SessionLocal
from app.workers import tasks as worker_tasks
from tests.integration.test_ingestion_roundtrip import ingest_everything


def _patch_worker(monkeypatch, fake_provider):
    settings = Settings(
        api_football_key="test",
        demo_mode=False,
        target_league_ids_raw="42",
        target_season=2025,
    )
    monkeypatch.setattr(worker_tasks, "get_settings", lambda: settings)
    monkeypatch.setattr(worker_tasks, "make_provider", lambda settings=None: fake_provider)


def test_refresh_predictions_generates_syncs_and_backfills(db_session, fake_provider, monkeypatch):
    ingest_everything(fake_provider)
    _patch_worker(monkeypatch, fake_provider)

    stats = worker_tasks.refresh_predictions()
    assert stats["42"]["generated"] >= 1

    with SessionLocal() as db:
        # our Poisson prediction for the upcoming fixture…
        assert (
            db.query(Prediction)
            .filter(Prediction.fixture_id == 504, Prediction.model_version == "poisson-v1")
            .count()
            == 1
        )
        # …and the provider payload stored strictly separately
        external = db.query(ProviderPrediction).filter(ProviderPrediction.fixture_id == 504).one()
        assert external.payload["predictions"]["advice"]
        assert db.query(PredictionRun).filter(PredictionRun.model_version == "poisson-v1").count() >= 1
        # nothing backfilled yet — 504 has not finished
        assert db.query(Prediction).filter(Prediction.actual_result.isnot(None)).count() == 0

        fixture = db.get(Fixture, 504)
        fixture.status_short = "FT"
        fixture.home_goals, fixture.away_goals = 2, 0
        db.commit()

    stats2 = worker_tasks.refresh_predictions()
    assert stats2["backfilled_results"] >= 1
    with SessionLocal() as db:
        row = db.query(Prediction).filter(Prediction.fixture_id == 504).one()
        assert row.actual_result == "home"
        assert row.actual_home_goals == 2
        assert row.actual_away_goals == 0
