"""Dashboard aggregate endpoint: live, upcoming, recent, trending, insights."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.api.v1.fixtures import serialize_fixture
from app.core.config import get_settings
from app.db.models import Fixture
from app.db.session import get_db
from app.services.analytics import InsightService, TeamFormService

router = APIRouter()


@router.get("/dashboard")
def dashboard(
    league: int | None = Query(None),
    season: int | None = Query(None),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    league_id = league or (settings.target_league_ids[0] if settings.target_league_ids else None)
    resolved_season = season
    if resolved_season is None and league_id is not None:
        from app.db.models import Season

        current = (
            db.query(Season)
            .filter(Season.league_id == league_id, Season.is_current.is_(True))
            .first()
        )
        resolved_season = current.year if current else (
            settings.target_season if league_id in settings.target_league_ids else None
        )

    base = db.query(Fixture).options(joinedload(Fixture.home_team), joinedload(Fixture.away_team))
    if league_id is not None:
        base = base.filter(Fixture.league_id == league_id)
    if resolved_season is not None:
        base = base.filter(Fixture.season == resolved_season)

    live = base.filter(Fixture.is_live.is_(True)).order_by(Fixture.date_utc).all()
    upcoming = (
        base.filter(Fixture.is_live.is_(False), Fixture.status_short == "NS")
        .order_by(Fixture.date_utc.asc())
        .limit(6)
        .all()
    )
    recent = (
        base.filter(Fixture.status_short == "FT")
        .order_by(Fixture.date_utc.desc())
        .limit(6)
        .all()
    )

    trending = None
    insights = None
    model_pick = None
    form_by_team: dict[int, dict] = {}
    if league_id is not None and resolved_season is not None:
        service = InsightService(db)
        trending = service.league_trending(league_id, resolved_season)
        insights = service.league_insights(league_id, resolved_season)
        for row in trending["rising"] + trending["falling"]:
            form_by_team[row["team_id"]] = TeamFormService(db).form_summary(
                row["team_id"], league_id, resolved_season
            )
        from app.services.analytics import PredictionService

        model_pick = PredictionService(db).league_model_pick(league_id, resolved_season)

    return {
        "league_id": league_id,
        "season": resolved_season,
        "live": {"results": [serialize_fixture(f).model_dump() for f in live], "total": len(live)},
        "upcoming": {"results": [serialize_fixture(f).model_dump() for f in upcoming], "total": len(upcoming)},
        "recent": {"results": [serialize_fixture(f).model_dump() for f in recent], "total": len(recent)},
        "trending": trending,
        "insights": insights,
        "trending_form": form_by_team,
        "model_pick": model_pick,
    }
