"""Global search across teams, players, leagues (autocomplete)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.models import League, Player, Team
from app.db.session import get_db
from app.schemas.api import SearchHitOut

router = APIRouter()


@router.get("/search")
def search(
    q: str = Query(..., min_length=2, description="Search teams, players and leagues"),
    db: Session = Depends(get_db),
    limit: int = Query(5, ge=1, le=20),
):
    needle = f"%{q.strip()}%"
    hits: list[SearchHitOut] = []

    teams = (
        db.query(Team)
        .filter(Team.name.ilike(needle))
        .order_by(Team.name)
        .limit(limit)
        .all()
    )
    hits += [SearchHitOut(entity_type="team", id=t.id, label=t.name or "", detail=t.country) for t in teams]

    players = (
        db.query(Player)
        .filter(Player.name.ilike(needle))
        .order_by(Player.name)
        .limit(limit)
        .all()
    )
    hits += [SearchHitOut(entity_type="player", id=p.id, label=p.name or "") for p in players]

    leagues = (
        db.query(League)
        .filter(League.name.ilike(needle))
        .order_by(League.name)
        .limit(limit)
        .all()
    )
    hits += [
        SearchHitOut(entity_type="league", id=league.id, label=league.name or "", detail=league.country_name)
        for league in leagues
    ]

    hits += _fixture_hits(db, needle_for(q.strip()), limit)

    return {"query": q, "results": [hit.model_dump() for hit in hits], "total": len(hits)}


def needle_for(q: str) -> str:
    return f"%{q}%"


def _fixture_hits(db: Session, needle: str, limit: int) -> list[SearchHitOut]:
    from sqlalchemy import or_
    from sqlalchemy.orm import joinedload

    from app.db.models import Fixture

    numeric = int(needle.strip("%")) if needle.strip("%").isdigit() else None
    conditions = [Team.name.ilike(needle), Fixture.round.ilike(needle)]
    if numeric is not None:
        conditions.append(Fixture.id == numeric)
    rows = (
        db.query(Fixture)
        .options(joinedload(Fixture.home_team), joinedload(Fixture.away_team))
        .join(Team, (Fixture.home_team_id == Team.id) | (Fixture.away_team_id == Team.id))
        .filter(or_(*conditions))
        .order_by(Fixture.date_utc.desc())
        .distinct()
        .limit(limit)
        .all()
    )
    hits = []
    for fixture in rows:
        home = fixture.home_team.name if fixture.home_team else "—"
        away = fixture.away_team.name if fixture.away_team else "—"
        if fixture.home_goals is not None and fixture.away_goals is not None:
            label = f"{home} {fixture.home_goals}–{fixture.away_goals} {away}"
        else:
            label = f"{home} vs {away}"
        date_text = fixture.date_utc.date().isoformat() if fixture.date_utc else ""
        hits.append(
            SearchHitOut(
                entity_type="fixture",
                id=fixture.id,
                label=label,
                detail=fixture.round or date_text or None,
            )
        )
    return hits
