"""Read endpoints: players (master data + stored season statistics)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.models import Player, PlayerSeasonStatistic
from app.db.session import get_db
from app.schemas.api import PlayerOut, PlayerSeasonStatsOut

router = APIRouter()


@router.get("/players/{player_id}", response_model=PlayerOut)
def get_player(player_id: int, db: Session = Depends(get_db)):
    player = db.get(Player, player_id)
    if player is None:
        raise HTTPException(status_code=404, detail="Player not found")
    return PlayerOut.model_validate(player)


@router.get("/players/{player_id}/statistics")
def get_player_statistics(
    player_id: int,
    season: int | None = Query(None),
    db: Session = Depends(get_db),
):
    if db.get(Player, player_id) is None:
        raise HTTPException(status_code=404, detail="Player not found")
    query = db.query(PlayerSeasonStatistic).filter(PlayerSeasonStatistic.player_id == player_id)
    if season is not None:
        query = query.filter(PlayerSeasonStatistic.season == season)
    records = query.all()
    return {
        "results": [PlayerSeasonStatsOut.model_validate(r).model_dump() for r in records],
        "total": len(records),
    }


@router.get("/players/{player_id}/rating")
def get_player_rating(
    player_id: int,
    season: int | None = Query(None),
    league: int | None = Query(None),
    db: Session = Depends(get_db),
):
    from app.services.analytics import PlayerRatingService

    try:
        return PlayerRatingService(db).rating(player_id, league_id=league, season=season)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/players/{player_id}/overview")
def get_player_overview(
    player_id: int,
    season: int | None = Query(None),
    league: int | None = Query(None, alias="league"),
    db: Session = Depends(get_db),
):
    from app.services.analytics import PlayerFormService

    player = db.get(Player, player_id)
    if player is None:
        raise HTTPException(status_code=404, detail="Player not found")

    stats_query = db.query(PlayerSeasonStatistic).filter(PlayerSeasonStatistic.player_id == player_id)
    if season is not None:
        stats_query = stats_query.filter(PlayerSeasonStatistic.season == season)
    records = stats_query.order_by(PlayerSeasonStatistic.season.desc()).all()
    season_stats = None
    resolved_season = season
    if records:
        # Prefer a row matching the requested league, else the first (latest) record.
        preferred = next((r for r in records if league is not None and r.league_id == league), records[0])
        if resolved_season is None:
            resolved_season = preferred.season
        season_stats = PlayerSeasonStatsOut.model_validate(preferred).model_dump()
        season_stats.update(
            {
                "lineups": preferred.lineups,
                "minutes": preferred.minutes,
                "passes_total": preferred.passes_total,
                "passes_key": preferred.passes_key,
                "shots_on": preferred.shots_on,
                "tackles_total": preferred.tackles_total,
                "duels_won": preferred.duels_won,
                "cards_yellow": preferred.cards_yellow,
                "cards_red": preferred.cards_red,
            }
        )

    form = PlayerFormService(db).form_summary(player_id, league_id=league, season=resolved_season)

    return {
        "player": PlayerOut.model_validate(player).model_dump(),
        "season_statistics": season_stats,
        "form": form,
    }
