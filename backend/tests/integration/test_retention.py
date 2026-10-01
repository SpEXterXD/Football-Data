"""Retention pruning: prediction_runs keep the latest run per fixture; sync_runs age out."""

from datetime import UTC, datetime, timedelta

from app.core.config import Settings
from app.db.models import PredictionRun, SyncRun
from app.db.session import SessionLocal
from app.services.analytics import PredictionService
from app.services.maintenance import RetentionService
from tests.integration.test_ingestion_roundtrip import ingest_everything


def _runs_for_fixture(db, fixture_id: int) -> list[PredictionRun]:
    rows = db.query(PredictionRun).order_by(PredictionRun.id.desc()).all()
    return [row for row in rows if (row.params or {}).get("fixture_id") == fixture_id]


def _add_run(db, fixture_id: int, age_days: int, status: str = "completed") -> PredictionRun:
    run = PredictionRun(
        model_version="poisson-v1",
        run_type="scheduled",
        params={"fixture_id": fixture_id},
        status=status,
        started_at=datetime.now(UTC) - timedelta(days=age_days),
        finished_at=datetime.now(UTC) - timedelta(days=age_days),
    )
    db.add(run)
    return run


def test_refresh_league_skips_unchanged_inputs(db_session, fake_provider):
    ingest_everything(fake_provider)
    service = PredictionService(db_session)

    first = service.refresh_league(42, 2025)
    assert first["generated"] >= 1
    runs_after_first = db_session.query(PredictionRun).count()

    second = service.refresh_league(42, 2025)
    assert second["generated"] == 0
    assert second["skipped_unchanged"] == first["generated"]
    assert db_session.query(PredictionRun).count() == runs_after_first  # no run rows for skips


def test_refresh_league_regenerates_on_changed_inputs(db_session, fake_provider):
    ingest_everything(fake_provider)
    service = PredictionService(db_session)
    service.refresh_league(42, 2025)

    # a data change (season aggregate) must alter the inputs hash → regenerate
    from app.db.models import TeamSeasonStatistic

    row = (
        db_session.query(TeamSeasonStatistic)
        .filter(TeamSeasonStatistic.team_id == 101, TeamSeasonStatistic.season == 2025)
        .one()
    )
    row.goals_for = (row.goals_for or 0) + 1
    db_session.commit()

    second = service.refresh_league(42, 2025)
    assert second["generated"] >= 1


def test_refresh_league_regenerates_on_model_version_change(db_session, fake_provider):
    ingest_everything(fake_provider)
    from app.services.analytics.models.poisson import PoissonGoalModel

    class _RelabeledModel(PoissonGoalModel):
        version = "poisson-test-v2"

    PredictionService(db_session).refresh_league(42, 2025)
    relabeled = PredictionService(db_session, model=_RelabeledModel())
    stats = relabeled.refresh_league(42, 2025)

    # the hash includes the model version, so nothing can be reused
    assert stats["generated"] >= 1
    assert stats["skipped_unchanged"] == 0
    rows = (
        db_session.query(PredictionRun).filter(PredictionRun.model_version == "poisson-test-v2").count()
    )
    assert rows == stats["generated"]


def test_prune_prediction_runs_keeps_latest_per_fixture(db_session, fake_provider):
    ingest_everything(fake_provider)
    PredictionService(db_session).refresh_league(42, 2025)

    with SessionLocal() as db:
        # fixture 502: two old runs → only the newer survives the prune
        _add_run(db, 502, age_days=60)
        _add_run(db, 502, age_days=40)
        # fixture 501: a single 120-day-old run → it is the fixture's only/latest
        # run, so pruning must never delete it
        _add_run(db, 501, age_days=120)
        db.commit()

    stats = RetentionService(db_session).prune_prediction_runs()

    assert stats["deleted"] == 1  # only the 60-day-old 502 run is prunable
    with SessionLocal() as db:
        assert len(_runs_for_fixture(db, 502)) == 1
        remaining_502 = _runs_for_fixture(db, 502)[0]
        # sqlite returns naive datetimes; the stored run is older than the window
        started = remaining_502.started_at.replace(tzinfo=None)
        assert started < (datetime.now(UTC) - timedelta(days=30)).replace(tzinfo=None)
        assert len(_runs_for_fixture(db, 501)) == 1  # the only run for 501 survives


def test_prune_sync_runs_by_age(db_session):
    with SessionLocal() as db:
        db.add(SyncRun(job_name="old", status="success", started_at=datetime.now(UTC) - timedelta(days=120)))
        db.add(SyncRun(job_name="recent", status="success", started_at=datetime.now(UTC) - timedelta(days=1)))
        db.commit()

    stats = RetentionService(db_session, settings=Settings(sync_runs_retention_days=90)).prune_sync_runs()

    assert stats["deleted"] == 1
    names = [row.job_name for row in db_session.query(SyncRun).all()]
    assert "old" not in names and "recent" in names
