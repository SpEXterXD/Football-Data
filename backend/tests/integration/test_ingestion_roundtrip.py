"""End-to-end ingestion roundtrip: mocked provider → normalization → DB → read API.

Mirrors spec §16's integration requirement without any live API key.
"""

from app.db.models import (
    Fixture,
    FixtureEvent,
    FixturePlayerStatistic,
    FixtureStatistic,
    League,
    PlayerSeasonStatistic,
    Standing,
    Team,
    TeamSeasonStatistic,
    Venue,
)
from app.db.session import SessionLocal
from app.services.ingestion import (
    FixtureDetailSyncService,
    FixtureSyncService,
    InjuriesSyncService,
    LeagueSyncService,
    PlayersSyncService,
    StandingsSyncService,
    TeamSyncService,
)


def ingest_everything(fake_provider):
    with SessionLocal() as db:
        LeagueSyncService(db, fake_provider).sync_all()
        TeamSyncService(db, fake_provider).sync_league_season(42, 2025)
        FixtureSyncService(db, fake_provider).sync_season(42, 2025)
        StandingsSyncService(db, fake_provider).sync_league_season(42, 2025)
        FixtureDetailSyncService(db, fake_provider).sync(501)
        PlayersSyncService(db, fake_provider).sync_team_season(101, 2025, league_id=42)
        InjuriesSyncService(db, fake_provider).sync_league_season(42, 2025)


def counts():
    from sqlalchemy import func

    with SessionLocal() as db:
        return {
            "leagues": db.query(func.count(League.id)).scalar(),
            "teams": db.query(func.count(Team.id)).scalar(),
            "venues": db.query(func.count(Venue.id)).scalar(),
            "fixtures": db.query(func.count(Fixture.id)).scalar(),
            "events": db.query(func.count(FixtureEvent.id)).scalar(),
            "team_statistics": db.query(func.count(FixtureStatistic.id)).scalar(),
            "player_statistics": db.query(func.count(FixturePlayerStatistic.id)).scalar(),
            "standings": db.query(func.count(Standing.id)).scalar(),
            "team_season_stats": db.query(func.count(TeamSeasonStatistic.id)).scalar(),
            "player_season_stats": db.query(func.count(PlayerSeasonStatistic.id)).scalar(),
        }


def test_normalization_and_db_roundtrip(db_session, fake_provider):
    ingest_everything(fake_provider)
    c = counts()
    assert c["leagues"] == 1
    assert c["teams"] == 4
    assert c["venues"] == 4
    assert c["fixtures"] == 8
    assert c["events"] == 5
    assert c["team_statistics"] == 12
    assert c["player_statistics"] == 4
    assert c["standings"] == 4
    assert c["team_season_stats"] == 4
    assert c["player_season_stats"] == 4


def test_syncs_are_idempotent(db_session, fake_provider):
    ingest_everything(fake_provider)
    first = counts()
    ingest_everything(fake_provider)
    second = counts()
    assert first == second


def test_fixture_fields_normalized(db_session, fake_provider):
    ingest_everything(fake_provider)
    with SessionLocal() as db:
        fixture = db.get(Fixture, 501)
        assert fixture is not None
        assert fixture.status_short == "FT"
        assert fixture.is_live is False
        assert fixture.home_goals == 2
        assert fixture.away_goals == 1
        assert fixture.ht_home_goals == 1
        assert fixture.ft_home_goals == 2
        assert fixture.home_team_id == 101
        assert fixture.venue_name == "Alpha Park"
        live = db.get(Fixture, 503)
        assert live.is_live is True
        assert live.status_elapsed == 15
        ns = db.get(Fixture, 504)
        assert ns.home_goals is None  # not started → None, never 0


def test_player_statistics_flattened(db_session, fake_provider):
    ingest_everything(fake_provider)
    with SessionLocal() as db:
        row = (
            db.query(FixturePlayerStatistic)
            .filter(FixturePlayerStatistic.fixture_id == 501, FixturePlayerStatistic.player_id == 202)
            .one()
        )
        assert row.goals == 2
        assert float(row.rating) == 8.4
        assert row.is_captain is True
        assert row.is_substitute is False
        keeper = (
            db.query(FixturePlayerStatistic)
            .filter(FixturePlayerStatistic.player_id == 201)
            .one()
        )
        assert keeper.saves == 2
        assert keeper.conceded == 1


def test_standings_seeds_team_season_statistics(db_session, fake_provider):
    ingest_everything(fake_provider)
    with SessionLocal() as db:
        alpha = (
            db.query(TeamSeasonStatistic)
            .filter(TeamSeasonStatistic.team_id == 101, TeamSeasonStatistic.season == 2025)
            .one()
        )
        assert alpha.played == 1
        assert alpha.wins == 1
        assert alpha.goals_for == 2
        assert alpha.form == "W"


def test_read_api_serves_ingested_data(client, fake_provider):
    ingest_everything(fake_provider)

    health = client.get("/api/v1/health").json()
    assert health["status"] == "ok"
    assert health["demo_mode"] is False

    live = client.get("/api/v1/fixtures/live").json()
    assert live["total"] == 1
    assert live["results"][0]["id"] == 503

    fixtures = client.get("/api/v1/fixtures?status=FT&per_page=10").json()
    assert fixtures["total"] == 5
    assert fixtures["per_page"] == 10

    detail = client.get("/api/v1/fixtures/501").json()
    assert detail["home_team"]["name"] == "Alpha FC"
    assert detail["home_goals"] == 2

    missing = client.get("/api/v1/fixtures/999999")
    assert missing.status_code == 404

    team = client.get("/api/v1/teams/101").json()
    assert team["name"] == "Alpha FC"
    assert team["venue"]["name"] == "Alpha Park"

    stats = client.get("/api/v1/players/202/statistics?season=2025").json()
    assert stats["total"] == 1
    assert stats["results"][0]["goals"] == 3

    search = client.get("/api/v1/search?q=alpha").json()
    assert search["total"] >= 1
    assert search["results"][0]["label"] == "Alpha FC"

    short_query = client.get("/api/v1/search?q=a")
    assert short_query.status_code == 422
