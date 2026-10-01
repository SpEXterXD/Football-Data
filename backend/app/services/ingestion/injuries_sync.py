"""Injuries sync (league-season scope)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.models import Injury
from app.services.api_football.client import FootballDataProvider
from app.services.api_football.parsing import to_int, to_str
from app.services.ingestion.coverage import coverage_allows
from app.services.ingestion.normalize import upsert_player, upsert_team
from app.services.ingestion.sync_run import track_sync


class InjuriesSyncService:
    def __init__(self, db: Session, provider: FootballDataProvider) -> None:
        self.db = db
        self.provider = provider

    def sync_league_season(self, league_id: int, season: int) -> dict[str, int]:
        from app.db.models import League

        with track_sync(self.db, "sync_injuries", params={"league": league_id, "season": season}) as stats:
            league = self.db.get(League, league_id)
            if not coverage_allows(league.coverage if league else None, "injuries"):
                stats["skipped"] = "injuries not covered for this league"
                return stats
            payload = self.provider.get_injuries(league=league_id, season=season)
            for item in payload.get("response", []):
                player = upsert_player(self.db, item.get("player"))
                team = upsert_team(self.db, item.get("team"))
                fixture_id = to_int(item.get("fixture", {}).get("id")) if item.get("fixture") else None
                injury_type = to_str((item.get("player") or {}).get("type"))
                existing = (
                    self.db.query(Injury)
                    .filter(
                        Injury.player_id == (player.id if player else None),
                        Injury.fixture_id == fixture_id,
                        Injury.injury_type == injury_type,
                    )
                    .one_or_none()
                ) if player else None
                if existing is not None:
                    continue
                self.db.add(
                    Injury(
                        fixture_id=fixture_id,
                        league_id=to_int((item.get("league") or {}).get("id")),
                        season=to_int((item.get("league") or {}).get("season")),
                        player_id=player.id if player else None,
                        player_name=to_str((item.get("player") or {}).get("name")),
                        team_id=team.id if team else None,
                        injury_type=injury_type,
                        reason=to_str(item.get("details")) or to_str((item.get("player") or {}).get("reason")),
                    )
                )
                stats["injuries"] = stats.get("injuries", 0) + 1
            self.db.commit()
        return stats
