"""Read endpoints: player & team comparisons (rule-table verdicts, docs/ANALYTICS.md §2).

Registered before the `/players/{id}` / `/teams/{id}` routes so "compare" is
never captured as an int path parameter.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.analytics import PlayerComparisonService, TeamComparisonService

router = APIRouter()


@router.get("/players/compare")
def compare_players(
    a: int = Query(..., description="First player id"),
    b: int = Query(..., description="Second player id"),
    season: int | None = Query(None),
    league: int | None = Query(None),
    db: Session = Depends(get_db),
):
    try:
        return PlayerComparisonService(db).compare(a, b, season=season, league_id=league)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/teams/compare")
def compare_teams(
    a: int = Query(..., description="First team id"),
    b: int = Query(..., description="Second team id"),
    season: int | None = Query(None),
    league: int | None = Query(None),
    db: Session = Depends(get_db),
):
    try:
        return TeamComparisonService(db).compare(a, b, season=season, league_id=league)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
