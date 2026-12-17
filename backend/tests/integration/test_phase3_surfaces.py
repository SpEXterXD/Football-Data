"""Phase 3 surface tests: form services, insight rules, and the new UI-facing endpoints."""

from app.db.session import SessionLocal
from app.services.analytics import InsightService, PlayerFormService, TeamFormService
from app.services.ingestion import FixtureDetailSyncService
from tests.integration.test_ingestion_roundtrip import ingest_everything


def test_team_form_summary(db_session, fake_provider):
    ingest_everything(fake_provider)
    summary = TeamFormService(db_session).form_summary(101, 42, 2025)
    assert summary["last5"]["form"] == "WWW"  # fixtures 501, 507, 508 — all Alpha wins
    assert summary["last5"]["ppg"] == 3.0
    assert summary["last5"]["goals_for"] == 5
    assert summary["season"]["played"] == 1  # from standings baseline (507/508 not re-synced there)
    assert summary["season"]["ppg"] == 3.0


def test_player_form_summary(db_session, fake_provider):
    ingest_everything(fake_provider)
    with SessionLocal() as db:
        FixtureDetailSyncService(db, fake_provider).sync(507)
        FixtureDetailSyncService(db, fake_provider).sync(508)
    form = PlayerFormService(db_session).form_summary(202, league_id=42, season=2025)
    assert form["matches_available"] == 3
    assert form["windows"]["3"] == 8.4
    assert form["season_avg_rating"] == 8.4
    assert form["trend"] == "stable"  # 3 matches in the window, delta vs season avg is 0
    assert form["goals_in_log"] == 6  # canned player stats carry 2 goals per match
    assert len(form["recent_matches"]) == 3


def test_insight_rules_fire(db_session, fake_provider):
    ingest_everything(fake_provider)
    with SessionLocal() as db:
        FixtureDetailSyncService(db, fake_provider).sync(507)
        FixtureDetailSyncService(db, fake_provider).sync(508)
    payload = InsightService(db_session).league_insights(42, 2025)
    codes = {i["code"] for i in payload["results"]}
    assert "team_win_streak" in codes  # Alpha: 3 wins in last 5
    assert "player_goal_streak" in codes  # Rex Striker: 6 goals in last 3
    for insight in payload["results"]:
        assert insight["severity"] in ("positive", "negative", "warning", "info")
        assert insight["evidence"]


def test_trending_shape(db_session, fake_provider):
    ingest_everything(fake_provider)
    trending = InsightService(db_session).league_trending(42, 2025)
    # Teams have at most 3-4 finished matches; trending needs a full recent window
    # plus >= 3 previous — likely empty, but the shape must hold either way.
    assert "rising" in trending and "falling" in trending
    for row in trending["rising"] + trending["falling"]:
        assert {"team_id", "team_name", "recent_ppg", "previous_ppg", "delta"} <= set(row)


def test_match_center_endpoints(client, fake_provider):
    ingest_everything(fake_provider)

    events = client.get("/api/v1/fixtures/501/events").json()
    assert events["total"] == 5
    assert events["results"][0]["type"] == "Goal"
    assert events["results"][0]["minute"] == 23

    lineups = client.get("/api/v1/fixtures/501/lineups").json()
    assert lineups["total"] == 2
    alpha = next(lu for lu in lineups["results"] if lu["team_id"] == 101)
    assert alpha["formation"] == "4-3-3"
    assert len(alpha["starters"]) == 2
    assert len(alpha["substitutes"]) == 2

    stats = client.get("/api/v1/fixtures/501/statistics").json()
    assert stats["total"] == 2
    first = stats["results"][0]
    assert first["stats"][0]["type"] == "Ball Possession"
    assert first["stats"][0]["value"] == "58%"

    missing = client.get("/api/v1/fixtures/999999/events")
    assert missing.status_code == 404


def test_lineups_payload_and_query_count(client, fake_provider):
    """Lineups payload stays stable and the endpoint batches its lookups (no N+1)."""
    from sqlalchemy import event

    from app.db.session import engine

    ingest_everything(fake_provider)
    with SessionLocal() as db:
        FixtureDetailSyncService(db, fake_provider).sync(501)

    statements: list[str] = []

    def _record(_conn, _cursor, statement, _parameters, _context, _executemany):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", _record)
    try:
        response = client.get("/api/v1/fixtures/501/lineups")
    finally:
        event.remove(engine, "before_cursor_execute", _record)

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    alpha = next(lu for lu in body["results"] if lu["team_id"] == 101)
    assert alpha["team_name"] == "Alpha FC"
    assert alpha["team_logo"] is None
    assert alpha["formation"] == "4-3-3"
    assert len(alpha["starters"]) == 2
    assert len(alpha["substitutes"]) == 2

    selects = [s for s in statements if s.lstrip().upper().startswith("SELECT")]
    # fixture existence + lineups + batched teams + batched players = 4 selects;
    # the old per-lineup loop needed 6+ and grows with team count.
    assert len(selects) <= 4


def test_team_and_player_overview(client, fake_provider):
    ingest_everything(fake_provider)

    overview = client.get("/api/v1/teams/101/overview?season=2025").json()
    assert overview["team"]["name"] == "Alpha FC"
    assert overview["standings"]["rank"] == 1
    assert overview["form"]["last5"]["form"] == "WWW"
    assert overview["season_statistics"]["wins"] == 1
    assert len(overview["squad"]) == 2
    assert len(overview["recent_fixtures"]) == 3
    assert overview["upcoming_fixtures"][0]["status"]["short"] in ("NS", "1H")

    player = client.get("/api/v1/players/202/overview?season=2025").json()
    assert player["player"]["name"] == "Rex Striker"
    assert player["season_statistics"]["goals"] == 3
    assert player["form"]["season_avg_rating"] == 8.4

    missing = client.get("/api/v1/teams/999/overview")
    assert missing.status_code == 404


def test_league_standings_and_top_lists(client, fake_provider):
    ingest_everything(fake_provider)

    standings = client.get("/api/v1/leagues/42/standings?season=2025").json()
    assert standings["total"] == 4
    assert standings["results"][0]["team_name"] == "Alpha FC"
    assert standings["results"][0]["points"] == 3

    scorers = client.get("/api/v1/leagues/42/topscorers?season=2025").json()
    assert scorers["total"] >= 1
    assert scorers["results"][0]["player_name"] == "Rex Striker"
    assert scorers["results"][0]["goals"] == 3

    assists = client.get("/api/v1/leagues/42/topassists?season=2025").json()
    assert assists["results"][0]["player_name"] == "Dara Wing"
    assert assists["results"][0]["assists"] == 2


def test_dashboard_aggregate(client, fake_provider):
    ingest_everything(fake_provider)

    payload = client.get("/api/v1/dashboard?league=42&season=2025").json()
    assert payload["league_id"] == 42
    assert payload["live"]["total"] == 1
    assert payload["upcoming"]["total"] >= 1
    assert payload["recent"]["total"] >= 1
    assert payload["insights"] is not None and "results" in payload["insights"]
    assert payload["trending"] is not None and "rising" in payload["trending"]
    # no stored predictions yet → empty model pick, never a placeholder
    assert payload["model_pick"] is None

    from app.db.session import SessionLocal
    from app.services.analytics import PredictionService

    PredictionService(SessionLocal()).refresh_league(42, 2025)
    with_pick = client.get("/api/v1/dashboard?league=42&season=2025").json()
    pick = with_pick["model_pick"]
    assert pick is not None
    assert pick["fixture"]["id"] == 504  # the only NS fixture with a prediction
    assert pick["confidence"] in ("low", "medium", "high")
    assert pick["banner"].startswith("Predictions are probabilistic")


def test_search_includes_fixtures(client, fake_provider):
    ingest_everything(fake_provider)

    result = client.get("/api/v1/search?q=Alpha").json()
    fixture_hits = [r for r in result["results"] if r["entity_type"] == "fixture"]
    assert len(fixture_hits) >= 1
    # Most recent Alpha fixture first (an away win at Delta), then home matches.
    assert any("Alpha FC" in hit["label"] for hit in fixture_hits)


def test_team_and_player_overview_without_season_defaults_gracefully(client, fake_provider):
    ingest_everything(fake_provider)

    overview = client.get("/api/v1/teams/101/overview").json()
    assert overview["team"]["name"] == "Alpha FC"
    assert overview["standings"] is not None
    assert overview["standings"]["rank"] == 1
    assert overview["season_statistics"] is not None
    assert overview["season_statistics"]["wins"] == 1

    player = client.get("/api/v1/players/202/overview").json()
    assert player["player"]["name"] == "Rex Striker"
    assert player["season_statistics"] is not None
    assert player["season_statistics"]["goals"] == 3


def test_dashboard_without_season_resolves_fixtures(client, fake_provider):
    ingest_everything(fake_provider)

    payload = client.get("/api/v1/dashboard?league=42").json()
    assert payload["league_id"] == 42
    assert payload["season"] == 2025
    assert payload["recent"]["total"] >= 1


def test_dashboard_falls_back_when_target_season_has_no_fixtures(client, fake_provider, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "target_season", 2026)
    monkeypatch.setattr(get_settings(), "target_league_ids_raw", "42")
    ingest_everything(fake_provider)

    payload = client.get("/api/v1/dashboard").json()
    assert payload["league_id"] == 42
    assert payload["season"] == 2025
    assert payload["recent"]["total"] >= 1


