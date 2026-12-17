"""Read endpoints: teams."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.db.models import Fixture, Player, PlayerSeasonStatistic, Standing, Team, TeamSeasonStatistic
from app.db.session import get_db
from app.schemas.api import TeamOut
from app.services.analytics import TeamFormService

router = APIRouter()


@router.get("/teams/{team_id}", response_model=TeamOut)
def get_team(team_id: int, db: Session = Depends(get_db)):
    team = db.get(Team, team_id)
    if team is None:
        raise HTTPException(status_code=404, detail="Team not found")
    return TeamOut.model_validate(team)


def _standings_row(db: Session, team_id: int, season: int, league_id: int | None):
    query = db.query(Standing).filter(Standing.team_id == team_id, Standing.season == season)
    if league_id is not None:
        query = query.filter(Standing.league_id == league_id)
    return query.one_or_none()


@router.get("/teams/{team_id}/overview")
def get_team_overview(
    team_id: int,
    season: int | None = Query(None),
    league_id: int | None = Query(None, alias="league"),
    db: Session = Depends(get_db),
):
    team = db.get(Team, team_id)
    if team is None:
        raise HTTPException(status_code=404, detail="Team not found")

    from app.api.v1.fixtures import serialize_fixture

    stats_row = None
    standings_row = None
    resolved_league = league_id
    if season is None:
        latest_stat = (
            db.query(TeamSeasonStatistic.season, TeamSeasonStatistic.league_id)
            .filter(TeamSeasonStatistic.team_id == team_id)
            .order_by(TeamSeasonStatistic.season.desc())
            .first()
        )
        if latest_stat:
            season = latest_stat[0]
            if resolved_league is None:
                resolved_league = latest_stat[1]
        else:
            latest_fixture = (
                db.query(Fixture.season, Fixture.league_id)
                .filter((Fixture.home_team_id == team_id) | (Fixture.away_team_id == team_id))
                .order_by(Fixture.season.desc())
                .first()
            )
            if latest_fixture:
                season = latest_fixture[0]
                if resolved_league is None:
                    resolved_league = latest_fixture[1]

    if season is not None:
        standings_row = _standings_row(db, team_id, season, resolved_league)
        if standings_row is not None and resolved_league is None:
            resolved_league = standings_row.league_id

    if season is not None and resolved_league is not None:
        stats_row = (
            db.query(TeamSeasonStatistic)
            .filter(
                TeamSeasonStatistic.team_id == team_id,
                TeamSeasonStatistic.league_id == resolved_league,
                TeamSeasonStatistic.season == season,
            )
            .one_or_none()
        )

    base = (
        db.query(Fixture)
        .options(joinedload(Fixture.home_team), joinedload(Fixture.away_team))
        .filter(
            (Fixture.home_team_id == team_id) | (Fixture.away_team_id == team_id),
        )
    )
    if season is not None:
        base = base.filter(Fixture.season == season)
    if resolved_league is not None:
        base = base.filter(Fixture.league_id == resolved_league)

    recent = [
        serialize_fixture(f).model_dump()
        for f in base.filter(Fixture.status_short == "FT").order_by(Fixture.date_utc.desc()).limit(5)
    ]
    upcoming = [
        serialize_fixture(f).model_dump()
        for f in base.filter(Fixture.status_short.notin_(("FT", "AET", "PEN", "PST", "CANC", "ABD", "AWD", "WO")))
        .order_by(Fixture.date_utc.asc())
        .limit(5)
    ]

    squad_query = (
        db.query(Player, PlayerSeasonStatistic)
        .join(PlayerSeasonStatistic, PlayerSeasonStatistic.player_id == Player.id)
        .filter(PlayerSeasonStatistic.team_id == team_id)
    )
    if season is not None:
        squad_query = squad_query.filter(PlayerSeasonStatistic.season == season)
    squad = (
        squad_query
        .order_by(PlayerSeasonStatistic.appearances.desc().nullslast(), Player.name)
        .limit(40)
        .all()
    )

    form = TeamFormService(db).form_summary(team_id, resolved_league, season)

    def _standings_dict(row):
        if row is None:
            return None
        return {
            "league_id": row.league_id,
            "season": row.season,
            "rank": row.rank,
            "points": row.points,
            "goals_diff": row.goals_diff,
            "form": row.form,
            "description": row.description,
        }

    def _stats_dict(row):
        if row is None:
            return None
        keys = [
            "played", "wins", "draws", "losses", "goals_for", "goals_against",
            "home_played", "home_wins", "home_draws", "home_losses", "home_goals_for", "home_goals_against",
            "away_played", "away_wins", "away_draws", "away_losses", "away_goals_for", "away_goals_against",
            "form",
        ]
        return {k: getattr(row, k) for k in keys}

    return {
        "team": TeamOut.model_validate(team).model_dump(),
        "standings": _standings_dict(standings_row),
        "season_statistics": _stats_dict(stats_row),
        "form": form,
        "recent_fixtures": recent,
        "upcoming_fixtures": upcoming,
        "squad": [
            {
                "id": player.id,
                "name": player.name,
                "photo": player.photo,
                "position": stats.position,
                "appearances": stats.appearances,
                "goals": stats.goals,
                "assists": stats.assists,
                "rating": float(stats.rating) if stats.rating is not None else None,
            }
            for player, stats in squad
        ],
    }


@router.get("/teams/{team_id}/strength")
def get_team_strength(
    team_id: int,
    season: int | None = Query(None),
    league: int | None = Query(None),
    db: Session = Depends(get_db),
):
    from app.services.analytics import TeamStrengthService

    try:
        return TeamStrengthService(db).strength(team_id, league_id=league, season=season)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/teams/{team_id}/statistics")
def get_team_season_statistics(team_id: int, season: int, db: Session = Depends(get_db)):
    records = (
        db.query(TeamSeasonStatistic)
        .filter(TeamSeasonStatistic.team_id == team_id, TeamSeasonStatistic.season == season)
        .all()
    )
    from app.schemas.api import PagedOut

    rows = [
        {
            "league_id": r.league_id,
            "season": r.season,
            "played": r.played,
            "wins": r.wins,
            "draws": r.draws,
            "losses": r.losses,
            "goals_for": r.goals_for,
            "goals_against": r.goals_against,
            "home": {k[5:]: getattr(r, k) for k in
                     ("home_played", "home_wins", "home_draws", "home_losses", "home_goals_for", "home_goals_against")},
            "away": {k[5:]: getattr(r, k) for k in
                     ("away_played", "away_wins", "away_draws", "away_losses", "away_goals_for", "away_goals_against")},
            "form": r.form,
        }
        for r in records
    ]
    return PagedOut(results=rows, page=1, per_page=len(rows), total=len(rows))
