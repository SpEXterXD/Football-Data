"""Phase 4/5 analytics: ratings, strength, comparisons, predictions + endpoints."""

import math

from app.db.models import (
    Fixture,
    League,
    Prediction,
    PredictionRun,
    ProviderPrediction,
    TeamSeasonStatistic,
)
from app.db.session import SessionLocal
from app.services.analytics import (
    PlayerComparisonService,
    PlayerRatingService,
    PredictionService,
    TeamComparisonService,
    TeamStrengthService,
)
from app.services.ingestion import ProviderPredictionSyncService
from app.services.ingestion.fixture_detail_sync import FixtureDetailSyncService
from tests.integration.test_ingestion_roundtrip import ingest_everything

# ──────────────────────────────────────────────────────────────── player rating


def test_player_rating_is_explainable(db_session, fake_provider):
    ingest_everything(fake_provider)
    rating = PlayerRatingService(db_session).rating(202, league_id=42, season=2025)

    assert rating["weights_version"] == "player-score-v1"
    assert rating["position_profile"] == "ST"  # provider position "F"
    assert 0 <= rating["overall"] <= 100
    assert set(rating["components"]) == {
        "attack", "chance_creation", "finishing", "progression", "defense", "consistency", "recent_form",
    }
    for detail in rating["components"].values():
        assert "score" in detail and "weight" in detail and "inputs" in detail
    # Rex Striker: 3 goals + 1 assist in 170 minutes → attack component maxes out
    assert rating["components"]["attack"]["score"] == 100.0
    assert rating["components"]["attack"]["inputs"]["goal_contributions_per_90"] == round(90 * 4 / 170, 3)
    # small sample (2 appearances, 170 minutes) → shrunk toward neutral, low confidence
    assert rating["sample"]["appearances"] == 2
    assert rating["confidence"] == "low"


def test_player_rating_missing_stats_is_null_but_shaped(db_session, fake_provider):
    ingest_everything(fake_provider)
    # Rex exists but has no statistics for season 1999 → null payload, not an error.
    rating = PlayerRatingService(db_session).rating(202, league_id=42, season=1999)
    assert rating["overall"] is None
    assert rating["note"]


def test_goalkeeper_rating_uses_saves_and_skips_outfield_components(db_session, fake_provider):
    ingest_everything(fake_provider)
    rating = PlayerRatingService(db_session).rating(201, league_id=42, season=2025)

    assert rating["position_profile"] == "GK"
    # 5 saves in 180 minutes → exactly the 2.5/90 benchmark → 70
    assert rating["components"]["defense"]["score"] == 70.0
    assert rating["components"]["defense"]["inputs"]["saves_per_90"] == 2.5
    # outfield components are not applicable for a keeper → excluded, not zeroed
    for component in ("attack", "chance_creation", "finishing", "progression"):
        assert rating["components"][component]["score"] is None
    assert rating["overall"] is not None


# ─────────────────────────────────────────────────────────────── team strength


def test_team_strength_is_league_normalized(db_session, fake_provider):
    ingest_everything(fake_provider)
    strength = TeamStrengthService(db_session).strength(101, league_id=42, season=2025)

    assert strength["weights_version"] == "team-score-v2"
    assert set(strength["components"]) == {"attack", "defense", "consistency"}
    assert strength["league_context"]["avg_goals_for_per_game"] is not None
    # Alpha scored 2 in its only match (league avg is lower) → above-average attack
    assert strength["components"]["attack"]["score"] > 50
    assert strength["sample"]["played"] == 1


def test_team_strength_consistency_ignores_other_competitions(db_session, fake_provider):
    """A cup/other-league match must not affect the league-season consistency component."""
    from datetime import UTC, datetime

    ingest_everything(fake_provider)
    with SessionLocal() as db:
        db.add(League(id=999, name="Other Cup"))
        # Alpha: three league-42 wins (501/507/508); the cup thrashing must not count.
        db.add(
            Fixture(
                id=599,
                league_id=999,
                season=2025,
                date_utc=datetime(2025, 8, 1, tzinfo=UTC),
                status_short="FT",
                status_long="Match Finished",
                home_team_id=101,
                away_team_id=102,
                home_goals=0,
                away_goals=5,
            )
        )
        # Standings only recorded one match; widen the aggregate so the consistency
        # component is computed at all (needs >= MIN_TEAM_MATCHES).
        alpha = (
            db.query(TeamSeasonStatistic)
            .filter(TeamSeasonStatistic.team_id == 101, TeamSeasonStatistic.season == 2025)
            .one()
        )
        alpha.played, alpha.wins = 3, 3
        db.commit()

    strength = TeamStrengthService(db_session).strength(101, league_id=42, season=2025)
    assert strength["weights_version"] == "team-score-v2"
    assert strength["components"]["consistency"]["score"] == 100.0


def test_team_strength_missing_team(db_session, fake_provider):
    ingest_everything(fake_provider)
    try:
        TeamStrengthService(db_session).strength(999)
    except LookupError:
        pass
    else:
        raise AssertionError("expected LookupError")


# ────────────────────────────────────────────────────────────────── comparisons


def test_player_comparison_claims_and_verdict(db_session, fake_provider):
    ingest_everything(fake_provider)
    payload = PlayerComparisonService(db_session).compare(202, 204, season=2025, league_id=42)

    assert payload["version"] == "comparison-thresholds-v1"
    assert payload["subject_a"]["name"] == "Rex Striker"
    assert payload["subject_b"]["name"] == "Dara Wing"
    assert payload["claims"], "Rex dominates every shared metric — at least one claim"
    for claim in payload["claims"]:
        assert claim["winner_id"] in (202, 204)
        assert claim["text"]
    winner_ids = {c["winner_id"] for c in payload["claims"]}
    assert 202 in winner_ids  # Rex leads on rating and goals per 90
    assert payload["verdict"]["winner_id"] == 202  # and wins the comparison overall


def test_team_comparison_includes_h2h(db_session, fake_provider):
    ingest_everything(fake_provider)
    with SessionLocal() as db:
        FixtureDetailSyncService(db, fake_provider).sync(507)
        FixtureDetailSyncService(db, fake_provider).sync(508)
    payload = TeamComparisonService(db_session).compare(101, 104, season=2025, league_id=42)

    assert payload["h2h"]["played"] >= 1
    assert payload["h2h"]["a_wins"] + payload["h2h"]["b_wins"] + payload["h2h"]["draws"] == payload["h2h"]["played"]
    assert payload["h2h"]["last_meeting"]["fixture_id"]
    assert payload["claims"]
    assert payload["verdict"]["claims_a"] + payload["verdict"]["claims_b"] == len(payload["claims"])


# ────────────────────────────────────────────────────────────────── predictions


def test_prediction_generation_storage_and_idempotency(db_session, fake_provider):
    ingest_everything(fake_provider)
    service = PredictionService(db_session)

    payload = service.predict_fixture(504)  # NS fixture
    assert payload["model_version"] == "poisson-v1"
    assert payload["home_team"]["name"] == "Beta United"
    probs = payload["probabilities"]
    assert math.isclose(probs["home"] + probs["draw"] + probs["away"], 1.0, abs_tol=1e-3)
    assert payload["banner"].startswith("Predictions are probabilistic")
    assert payload["inputs"]["league_matches"] >= 1

    with SessionLocal() as db:
        stored = db.query(Prediction).filter(Prediction.fixture_id == 504).one()
        assert stored.predicted_score is not None
        runs = db.query(PredictionRun).filter(PredictionRun.model_version == "poisson-v1").all()
        assert len(runs) == 1
        assert runs[0].status == "completed"
        assert runs[0].params["inputs_hash"]

    # second call serves the stored row — no duplicate run or prediction
    second = service.predict_fixture(504)
    assert second["probabilities"] == probs
    with SessionLocal() as db:
        assert db.query(PredictionRun).count() == 2  # one per explicit run request
        assert db.query(Prediction).filter(Prediction.fixture_id == 504).count() == 1


def test_prediction_refuses_started_fixture_and_missing_fixture(db_session, fake_provider):
    ingest_everything(fake_provider)
    service = PredictionService(db_session)
    try:
        service.predict_fixture(501)  # finished
    except Exception as exc:
        assert "not-started" in str(exc) or "FT" in str(exc)
    else:
        raise AssertionError("expected refusal for a finished fixture")
    try:
        service.predict_fixture(999999)
    except LookupError:
        pass
    else:
        raise AssertionError("expected LookupError for unknown fixture")


def test_refresh_league_generates_for_upcoming_and_backfill(db_session, fake_provider):
    ingest_everything(fake_provider)
    stats = PredictionService(db_session).refresh_league(42, 2025)
    assert stats["generated"] >= 1

    # pretend fixture 504 finished 2-0 → backfill records the actual result
    with SessionLocal() as db:
        fixture = db.get(Fixture, 504)
        fixture.status_short = "FT"
        fixture.home_goals, fixture.away_goals = 2, 0
        db.commit()

    backfilled = PredictionService(db_session).backfill_results()
    assert backfilled >= 1
    with SessionLocal() as db:
        row = db.query(Prediction).filter(Prediction.fixture_id == 504).one()
        assert row.actual_result == "home"
        assert row.actual_home_goals == 2
        assert row.actual_away_goals == 0


def test_prediction_payload_exposes_markets_and_confidence(db_session, fake_provider):
    ingest_everything(fake_provider)
    service = PredictionService(db_session)
    payload = service.predict_fixture(504)

    assert payload["over_under_2_5"] is not None
    assert payload["btts"] is not None
    assert 0.0 <= payload["over_under_2_5"] <= 1.0
    assert 0.0 <= payload["btts"] <= 1.0
    assert payload["confidence"] in ("low", "medium", "high")
    # confidence derives from the season aggregates seeded by standings (1 match each)
    assert payload["confidence"] == "low"
    # payload markets are re-derived from stored (rounded) λ — within tolerance of predict()
    prediction = service.model.predict(service._features(db_session.get(Fixture, 504))[0])
    assert abs(payload["over_under_2_5"] - prediction.over_2_5) < 0.005
    assert abs(payload["btts"] - prediction.btts) < 0.005


def test_external_signal_sync_and_normalization(db_session, fake_provider):
    ingest_everything(fake_provider)
    stats = ProviderPredictionSyncService(db_session, fake_provider).sync_fixture(504)
    assert stats["stored"] == 1

    service = PredictionService(db_session)
    external = service.external_signal(504)
    assert external is not None
    assert external["provider"] == "API-Football"
    assert external["label"].startswith("External signal")
    assert external["advice"]
    assert external["raw"]

    missing = service.external_signal(501)
    assert missing is None


def test_sync_is_idempotent(db_session, fake_provider):
    ingest_everything(fake_provider)
    ProviderPredictionSyncService(db_session, fake_provider).sync_fixture(504)
    ProviderPredictionSyncService(db_session, fake_provider).sync_fixture(504)
    with SessionLocal() as db:
        assert db.query(ProviderPrediction).filter(ProviderPrediction.fixture_id == 504).count() == 1


# ──────────────────────────────────────────────────────────────────── endpoints


def test_analytics_endpoints(client, fake_provider):
    ingest_everything(fake_provider)

    rating = client.get("/api/v1/players/202/rating?season=2025&league=42").json()
    assert rating["overall"] is not None
    assert rating["weights_version"] == "player-score-v1"

    strength = client.get("/api/v1/teams/101/strength?season=2025&league=42").json()
    assert strength["components"]["attack"]["score"] is not None

    player_compare = client.get("/api/v1/players/compare?a=202&b=204&season=2025").json()
    assert player_compare["verdict"]["winner_id"] == 202

    team_compare = client.get("/api/v1/teams/compare?a=101&b=104&season=2025").json()
    assert "h2h" in team_compare

    missing = client.get("/api/v1/players/999/rating")
    assert missing.status_code == 404
    missing_team = client.get("/api/v1/teams/999/strength")
    assert missing_team.status_code == 404


def test_prediction_endpoints(client, fake_provider):
    ingest_everything(fake_provider)

    detail = client.get("/api/v1/fixtures/504/prediction").json()
    assert detail["model"]["model_version"] == "poisson-v1"
    assert detail["external"] is None  # not synced yet
    assert detail["banner"].startswith("Predictions are probabilistic")

    with SessionLocal() as db:
        ProviderPredictionSyncService(db, fake_provider).sync_fixture(504)

    with_external = client.get("/api/v1/fixtures/504/prediction").json()
    assert with_external["external"]["advice"]
    assert with_external["external"]["label"].startswith("External signal")

    finished = client.get("/api/v1/fixtures/501/prediction")
    assert finished.status_code == 404  # finished fixtures are never (re)predicted

    # league surface serves stored predictions for upcoming fixtures
    league = client.get("/api/v1/leagues/42/predictions?season=2025").json()
    assert league["total"] >= 1
    first = league["results"][0]
    assert first["fixture"]["id"] == 504
    assert first["prediction"]["predicted_score"]


def test_prediction_get_is_idempotent_and_post_forces_refresh(client, fake_provider):
    ingest_everything(fake_provider)

    first = client.get("/api/v1/fixtures/504/prediction")
    assert first.status_code == 200
    with SessionLocal() as db:
        runs_after_first = db.query(PredictionRun).count()

    second = client.get("/api/v1/fixtures/504/prediction")
    assert second.status_code == 200
    assert second.json()["model"]["probabilities"] == first.json()["model"]["probabilities"]
    with SessionLocal() as db:
        assert db.query(PredictionRun).count() == runs_after_first  # unchanged inputs → no new run

    # POST always regenerates
    refreshed = client.post("/api/v1/fixtures/504/prediction/refresh")
    assert refreshed.status_code == 200
    with SessionLocal() as db:
        assert db.query(PredictionRun).count() == runs_after_first + 1

    # POST on a finished fixture is refused
    assert client.post("/api/v1/fixtures/501/prediction/refresh").status_code == 404
