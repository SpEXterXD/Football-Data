"""Normalization + idempotent upserts from API-Football response items to DB rows.

Every helper is merge-on-natural-key: re-running a sync updates in place instead
of duplicating. Unknown values become None — never fabricated zeros.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.models import Coach, Fixture, League, Player, Season, Team, Venue
from app.services.api_football.client import FootballDataProvider
from app.services.api_football.parsing import (
    parse_date,
    parse_datetime_utc,
    to_bool,
    to_int,
    to_str,
)

SYNTHETIC_VENUE_BASE = 10_000_000


def upsert_league(db: Session, item: dict) -> League:
    league_data, country = item.get("league", {}), item.get("country", {}) or {}
    league = db.get(League, to_int(league_data.get("id")) or 0)
    if league is None:
        league = League(id=to_int(league_data.get("id")))
        db.add(league)
    league.name = to_str(league_data.get("name")) or league.name or f"League {league.id}"
    league.league_type = to_str(league_data.get("type"))
    league.country_name = to_str(country.get("name"))
    league.country_code = to_str(country.get("code"))
    league.country_flag = to_str(country.get("flag"))
    league.logo = to_str(league_data.get("logo"))
    league.raw = {"league": league_data, "country": country}
    db.flush()

    seasons = item.get("seasons") or []
    for season_data in seasons:
        year = to_int(season_data.get("year"))
        if year is None:
            continue
        season = (
            db.query(Season)
            .filter(Season.league_id == league.id, Season.year == year)
            .one_or_none()
        )
        if season is None:
            season = Season(league_id=league.id, year=year)
            db.add(season)
        season.start_date = parse_date(season_data.get("start"))
        season.end_date = parse_date(season_data.get("end"))
        season.is_current = bool(season_data.get("current"))
        season.coverage = season_data.get("coverage")
        # League-level coverage mirrors the current (or first) season's coverage so
        # coverage checks work without a season lookup.
        if season.coverage and (season.is_current or league.coverage is None):
            league.coverage = season.coverage
    db.flush()
    return league


def ensure_league_stub(db: Session, league_id: int | None, name: str | None, season_year: int | None) -> League | None:
    """Create a minimal league/season when fixture/live syncs meet an unknown league."""
    if league_id is None:
        return None
    league = db.get(League, league_id)
    if league is None:
        league = League(id=league_id, name=to_str(name) or f"League {league_id}")
        db.add(league)
        db.flush()
    if season_year is not None:
        season = (
            db.query(Season)
            .filter(Season.league_id == league.id, Season.year == season_year)
            .one_or_none()
        )
        if season is None:
            db.add(Season(league_id=league.id, year=season_year))
            db.flush()
    return league


def upsert_venue(db: Session, venue_data: dict | None) -> Venue | None:
    if not venue_data:
        return None
    venue_id = to_int(venue_data.get("id"))
    name = to_str(venue_data.get("name"))
    if venue_id is None or venue_id <= 0:
        if not name:
            return None
        # Deterministic synthetic id for venues the API reports without an id.
        venue_id = SYNTHETIC_VENUE_BASE + (abs(hash(name)) % 9_000_000)
    venue = db.get(Venue, venue_id)
    if venue is None:
        venue = Venue(id=venue_id)
        db.add(venue)
    venue.name = name
    venue.address = to_str(venue_data.get("address"))
    venue.city = to_str(venue_data.get("city"))
    venue.country = to_str(venue_data.get("country"))
    venue.capacity = to_int(venue_data.get("capacity"))
    venue.surface = to_str(venue_data.get("surface"))
    venue.image = to_str(venue_data.get("image"))
    db.flush()
    return venue


def upsert_team(db: Session, team_data: dict | None, venue_data: dict | None = None) -> Team | None:
    if not team_data or to_int(team_data.get("id")) is None:
        return None
    team = db.get(Team, to_int(team_data.get("id")))
    if team is None:
        team = Team(id=to_int(team_data.get("id")))
        db.add(team)
    team.name = to_str(team_data.get("name")) or team.name or f"Team {team.id}"
    team.code = to_str(team_data.get("code"))
    team.country = to_str(team_data.get("country"))
    team.founded = to_int(team_data.get("founded"))
    national = to_bool(team_data.get("national"))
    if national is not None:
        team.national = national
    team.logo = to_str(team_data.get("logo"))
    if venue_data is not None:
        venue = upsert_venue(db, venue_data)
        if venue is not None:
            team.venue_id = venue.id
    db.flush()
    return team


def upsert_coach(db: Session, coach_data: dict | None, team_id: int | None = None) -> Coach | None:
    if not coach_data or to_int(coach_data.get("id")) is None:
        return None
    coach = db.get(Coach, to_int(coach_data.get("id")))
    if coach is None:
        coach = Coach(id=to_int(coach_data.get("id")))
        db.add(coach)
    coach.name = to_str(coach_data.get("name"))
    coach.first_name = to_str(coach_data.get("firstname"))
    coach.last_name = to_str(coach_data.get("lastname"))
    coach.age = to_int(coach_data.get("age"))
    birth = coach_data.get("birth") or {}
    coach.birth_date = parse_date(birth.get("date"))
    coach.birth_place = to_str(birth.get("place"))
    coach.birth_country = to_str(birth.get("country"))
    coach.nationality = to_str(coach_data.get("nationality"))
    coach.height = to_str(coach_data.get("height"))
    coach.weight = to_str(coach_data.get("weight"))
    coach.photo = to_str(coach_data.get("photo"))
    coach.career = coach_data.get("career")
    if team_id is not None:
        coach.team_id = team_id
    db.flush()
    return coach


def upsert_player(db: Session, player_data: dict | None) -> Player | None:
    if not player_data or to_int(player_data.get("id")) is None:
        return None
    player = db.get(Player, to_int(player_data.get("id")))
    if player is None:
        player = Player(id=to_int(player_data.get("id")))
        db.add(player)
    player.name = to_str(player_data.get("name")) or player.name or f"Player {player.id}"
    player.first_name = to_str(player_data.get("firstname"))
    player.last_name = to_str(player_data.get("lastname"))
    player.age = to_int(player_data.get("age"))
    birth = player_data.get("birth") or {}
    player.birth_date = parse_date(birth.get("date"))
    player.birth_place = to_str(birth.get("place"))
    player.birth_country = to_str(birth.get("country"))
    player.nationality = to_str(player_data.get("nationality"))
    player.height = to_str(player_data.get("height"))
    player.weight = to_str(player_data.get("weight"))
    player.photo = to_str(player_data.get("photo"))
    db.flush()
    return player


def fixture_upsert(db: Session, item: dict, provider: FootballDataProvider | None = None) -> Fixture:
    fixture_data = item.get("fixture", {}) or {}
    league_data = item.get("league", {}) or {}
    teams_data = item.get("teams", {}) or {}
    goals = item.get("goals", {}) or {}
    score = item.get("score", {}) or {}
    status = fixture_data.get("status", {}) or {}
    venue_data = fixture_data.get("venue", {}) or {}

    home = upsert_team(db, teams_data.get("home"))
    away = upsert_team(db, teams_data.get("away"))
    league = ensure_league_stub(
        db, to_int(league_data.get("id")), league_data.get("name"), to_int(league_data.get("season"))
    )
    venue = upsert_venue(db, venue_data)

    fixture_id = to_int(fixture_data.get("id"))
    fixture = db.get(Fixture, fixture_id)
    if fixture is None:
        fixture = Fixture(id=fixture_id)
        db.add(fixture)

    fixture.league_id = league.id if league else None
    fixture.season = to_int(league_data.get("season"))
    fixture.round = to_str(league_data.get("round"))
    fixture.date_utc = parse_datetime_utc(fixture_data.get("date"))
    fixture.timestamp = to_int(fixture_data.get("timestamp"))
    fixture.status_short = to_str(status.get("short"))
    fixture.status_long = to_str(status.get("long"))
    fixture.status_elapsed = to_int(status.get("elapsed"))
    fixture.status_extra = to_int(status.get("extra"))
    from app.services.ingestion.coverage import is_live_status

    fixture.is_live = is_live_status(fixture.status_short)
    fixture.venue_id = venue.id if venue else None
    fixture.venue_name = to_str(venue_data.get("name"))
    fixture.venue_city = to_str(venue_data.get("city"))
    fixture.referee = to_str(fixture_data.get("referee"))
    fixture.home_team_id = home.id if home else None
    fixture.away_team_id = away.id if away else None
    fixture.home_winner = to_bool(teams_data.get("home", {}).get("winner"))
    fixture.away_winner = to_bool(teams_data.get("away", {}).get("winner"))
    fixture.home_goals = to_int(goals.get("home"))
    fixture.away_goals = to_int(goals.get("away"))
    for prefix, key in (("ht", "halftime"), ("ft", "fulltime"), ("et", "extratime"), ("pen", "penalty")):
        block = score.get(key) or {}
        setattr(fixture, f"{prefix}_home_goals", to_int(block.get("home")))
        setattr(fixture, f"{prefix}_away_goals", to_int(block.get("away")))
    db.flush()
    return fixture
