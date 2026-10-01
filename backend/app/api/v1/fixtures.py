"""Read endpoints: fixtures (filtered list, live, detail)."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.api.deps import paginate, pagination_params
from app.db.models import (
    Fixture,
    FixtureEvent,
    FixtureLineup,
    FixtureLineupPlayer,
    FixtureStatistic,
    Team,
)
from app.db.session import get_db
from app.schemas.api import FixtureOut, FixtureStatusOut, FixtureTeamOut

router = APIRouter()

LIVE_STATUSES = ("1H", "HT", "2H", "ET", "BT", "P", "LIVE")


def serialize_fixture(fixture: Fixture) -> FixtureOut:
    def team_out(relation, winner_flag: bool | None) -> FixtureTeamOut:
        if relation is None:
            return FixtureTeamOut(id=None, name=None, logo=None, winner=winner_flag)
        return FixtureTeamOut(
            id=relation.id, name=relation.name, logo=relation.logo, winner=winner_flag
        )

    return FixtureOut(
        id=fixture.id,
        league_id=fixture.league_id,
        season=fixture.season,
        round=fixture.round,
        date_utc=fixture.date_utc,
        status=FixtureStatusOut(
            short=fixture.status_short,
            long=fixture.status_long,
            elapsed=fixture.status_elapsed,
        ),
        is_live=fixture.is_live,
        venue_name=fixture.venue_name,
        venue_city=fixture.venue_city,
        referee=fixture.referee,
        home_team=team_out(fixture.home_team, fixture.home_winner),
        away_team=team_out(fixture.away_team, fixture.away_winner),
        home_goals=fixture.home_goals,
        away_goals=fixture.away_goals,
        ht_home_goals=fixture.ht_home_goals,
        ht_away_goals=fixture.ht_away_goals,
        ft_home_goals=fixture.ft_home_goals,
        ft_away_goals=fixture.ft_away_goals,
    )


def _base_query(db: Session):
    return db.query(Fixture).options(joinedload(Fixture.home_team), joinedload(Fixture.away_team))


@router.get("/fixtures/live")
def live_fixtures(db: Session = Depends(get_db)):
    rows = (
        _base_query(db)
        .filter(Fixture.is_live.is_(True))
        .order_by(Fixture.date_utc)
        .all()
    )
    return {"results": [serialize_fixture(f).model_dump() for f in rows], "total": len(rows)}


@router.get("/fixtures/{fixture_id}", response_model=FixtureOut)
def get_fixture(fixture_id: int, db: Session = Depends(get_db)):
    fixture = _base_query(db).filter(Fixture.id == fixture_id).one_or_none()
    if fixture is None:
        raise HTTPException(status_code=404, detail="Fixture not found")
    return serialize_fixture(fixture)


@router.get("/fixtures/{fixture_id}/events")
def get_fixture_events(fixture_id: int, db: Session = Depends(get_db)):
    if db.get(Fixture, fixture_id) is None:
        raise HTTPException(status_code=404, detail="Fixture not found")
    events = (
        db.query(FixtureEvent)
        .filter(FixtureEvent.fixture_id == fixture_id)
        .order_by(FixtureEvent.event_index)
        .all()
    )
    return {
        "results": [
            {
                "index": e.event_index,
                "minute": e.time_elapsed,
                "extra": e.time_extra,
                "type": e.event_type,
                "detail": e.detail,
                "team_id": e.team_id,
                "player_id": e.player_id,
                "player_name": e.player_name,
                "assist_id": e.assist_id,
                "assist_name": e.assist_name,
                "comments": e.comments,
            }
            for e in events
        ],
        "total": len(events),
    }


@router.get("/fixtures/{fixture_id}/lineups")
def get_fixture_lineups(fixture_id: int, db: Session = Depends(get_db)):
    if db.get(Fixture, fixture_id) is None:
        raise HTTPException(status_code=404, detail="Fixture not found")
    lineups = db.query(FixtureLineup).filter(FixtureLineup.fixture_id == fixture_id).all()
    # Batched lookups: one query per table instead of one per lineup (N+1).
    team_ids = {lineup.team_id for lineup in lineups if lineup.team_id is not None}
    teams = {t.id: t for t in db.query(Team).filter(Team.id.in_(team_ids))} if team_ids else {}
    players = (
        db.query(FixtureLineupPlayer)
        .filter(FixtureLineupPlayer.fixture_id == fixture_id)
        .order_by(FixtureLineupPlayer.team_id, FixtureLineupPlayer.shirt_number)
        .all()
        if lineups
        else []
    )
    players_by_team: dict[int, list[FixtureLineupPlayer]] = {}
    for player in players:
        players_by_team.setdefault(player.team_id, []).append(player)

    results = []
    for lineup in lineups:
        team = teams.get(lineup.team_id)
        team_players = players_by_team.get(lineup.team_id, [])
        starters = [p for p in team_players if p.is_starter]
        substitutes = [p for p in team_players if not p.is_starter]
        results.append(
            {
                "team_id": lineup.team_id,
                "team_name": team.name if team else None,
                "team_logo": team.logo if team else None,
                "formation": lineup.formation,
                "starters": [_lineup_player(p) for p in starters],
                "substitutes": [_lineup_player(p) for p in substitutes],
            }
        )
    return {"results": results, "total": len(results)}


def _lineup_player(p: FixtureLineupPlayer) -> dict:
    return {
        "player_id": p.player_id,
        "player_name": p.player_name,
        "shirt_number": p.shirt_number,
        "position": p.position,
        "grid": p.grid,
    }


@router.get("/fixtures/{fixture_id}/statistics")
def get_fixture_statistics(fixture_id: int, db: Session = Depends(get_db)):
    if db.get(Fixture, fixture_id) is None:
        raise HTTPException(status_code=404, detail="Fixture not found")
    stats = (
        db.query(FixtureStatistic)
        .options(joinedload(FixtureStatistic.team))
        .filter(FixtureStatistic.fixture_id == fixture_id)
        .all()
    )
    grouped: dict[int, dict] = {}
    for stat in stats:
        entry = grouped.setdefault(
            stat.team_id,
            {"team_id": stat.team_id, "team_name": stat.team.name if stat.team else None, "stats": []},
        )
        entry["stats"].append({"type": stat.stat_type, "value": stat.stat_value})
    ordered = sorted(grouped.values(), key=lambda g: g["team_id"] or 0)
    return {"results": ordered, "total": len(ordered)}


@router.get("/fixtures/{fixture_id}/prediction")
def get_fixture_prediction(fixture_id: int, db: Session = Depends(get_db)):
    """Our Poisson model output + the labelled external signal, never merged."""
    from app.services.analytics import PredictionNotPossible, PredictionService
    from app.services.analytics.config import PREDICTION_BANNER

    if db.get(Fixture, fixture_id) is None:
        raise HTTPException(status_code=404, detail="Fixture not found")
    service = PredictionService(db)
    try:
        model = service.serve_fixture(fixture_id)
    except PredictionNotPossible as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "fixture_id": fixture_id,
        "model": model,
        "external": service.external_signal(fixture_id),
        "banner": PREDICTION_BANNER,
    }


@router.post("/fixtures/{fixture_id}/prediction/refresh")
def refresh_fixture_prediction(fixture_id: int, db: Session = Depends(get_db)):
    """Forced regeneration of the prediction (bypasses the unchanged-inputs skip)."""
    from app.services.analytics import PredictionNotPossible, PredictionService
    from app.services.analytics.config import PREDICTION_BANNER

    if db.get(Fixture, fixture_id) is None:
        raise HTTPException(status_code=404, detail="Fixture not found")
    service = PredictionService(db)
    try:
        model = service.refresh_fixture(fixture_id)
    except PredictionNotPossible as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "fixture_id": fixture_id,
        "model": model,
        "external": service.external_signal(fixture_id),
        "banner": PREDICTION_BANNER,
    }


@router.get("/fixtures")
def list_fixtures(
    db: Session = Depends(get_db),
    league: int | None = Query(None),
    season: int | None = Query(None),
    team: int | None = Query(None),
    match_date: date | None = Query(None, alias="date"),
    status: str | None = Query(None, description="Comma-separated status shorts, e.g. FT,NS"),
    live: bool | None = Query(None),
    round: str | None = Query(None),
    from_date: date | None = Query(None, alias="from"),
    to_date: date | None = Query(None, alias="to"),
    pagination: tuple[int, int] = Depends(pagination_params),
):
    page, per_page = pagination
    query = _base_query(db)
    if league is not None:
        query = query.filter(Fixture.league_id == league)
    if season is not None:
        query = query.filter(Fixture.season == season)
    if team is not None:
        query = query.filter((Fixture.home_team_id == team) | (Fixture.away_team_id == team))
    if match_date is not None:
        next_day = date.fromordinal(match_date.toordinal() + 1)
        query = query.filter(Fixture.date_utc >= match_date, Fixture.date_utc < next_day)
    if from_date is not None:
        query = query.filter(Fixture.date_utc >= from_date)
    if to_date is not None:
        query = query.filter(Fixture.date_utc <= to_date)
    if round is not None:
        query = query.filter(Fixture.round == round)
    if live:
        query = query.filter(Fixture.is_live.is_(True))
    elif live is False:
        query = query.filter(Fixture.is_live.is_(False))
    if status:
        shorts = tuple(s.strip().upper() for s in status.split(",") if s.strip())
        query = query.filter(Fixture.status_short.in_(shorts))
    rows = query.order_by(Fixture.date_utc).all()
    return paginate([serialize_fixture(f).model_dump() for f in rows], page, per_page)
