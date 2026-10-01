"""Season aggregates, standings, injuries, transfers, head-to-head."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JSONType, Numeric4_2, utcnow


class TeamSeasonStatistic(Base):
    __tablename__ = "team_season_statistics"
    __table_args__ = (
        UniqueConstraint(
            "team_id", "league_id", "season", name="uq_team_season_stats_team_league_season"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), index=True)
    league_id: Mapped[int] = mapped_column(ForeignKey("leagues.id"), index=True)
    season: Mapped[int] = mapped_column(Integer)

    played: Mapped[int | None] = mapped_column(Integer)
    wins: Mapped[int | None] = mapped_column(Integer)
    draws: Mapped[int | None] = mapped_column(Integer)
    losses: Mapped[int | None] = mapped_column(Integer)
    goals_for: Mapped[int | None] = mapped_column(Integer)
    goals_against: Mapped[int | None] = mapped_column(Integer)

    home_played: Mapped[int | None] = mapped_column(Integer)
    home_wins: Mapped[int | None] = mapped_column(Integer)
    home_draws: Mapped[int | None] = mapped_column(Integer)
    home_losses: Mapped[int | None] = mapped_column(Integer)
    home_goals_for: Mapped[int | None] = mapped_column(Integer)
    home_goals_against: Mapped[int | None] = mapped_column(Integer)

    away_played: Mapped[int | None] = mapped_column(Integer)
    away_wins: Mapped[int | None] = mapped_column(Integer)
    away_draws: Mapped[int | None] = mapped_column(Integer)
    away_losses: Mapped[int | None] = mapped_column(Integer)
    away_goals_for: Mapped[int | None] = mapped_column(Integer)
    away_goals_against: Mapped[int | None] = mapped_column(Integer)

    # API-Football form string, e.g. "WWDLW" (newest last).
    form: Mapped[str | None] = mapped_column(String(20))

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class PlayerSeasonStatistic(Base):
    __tablename__ = "player_season_statistics"
    __table_args__ = (
        UniqueConstraint(
            "player_id",
            "team_id",
            "league_id",
            "season",
            name="uq_player_season_stats_player_team_league_season",
        ),
        Index("ix_player_season_stats_player_season", "player_id", "season"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"))
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"))
    league_id: Mapped[int | None] = mapped_column(ForeignKey("leagues.id"))
    season: Mapped[int] = mapped_column(Integer)

    appearances: Mapped[int | None] = mapped_column(Integer)
    lineups: Mapped[int | None] = mapped_column(Integer)
    minutes: Mapped[int | None] = mapped_column(Integer)
    position: Mapped[str | None] = mapped_column(String(30))
    rating: Mapped[float | None] = mapped_column(Numeric4_2)
    is_captain: Mapped[bool | None] = mapped_column()

    substitutes_in: Mapped[int | None] = mapped_column(Integer)
    substitutes_out: Mapped[int | None] = mapped_column(Integer)

    shots_total: Mapped[int | None] = mapped_column(Integer)
    shots_on: Mapped[int | None] = mapped_column(Integer)
    goals: Mapped[int | None] = mapped_column(Integer)
    conceded: Mapped[int | None] = mapped_column(Integer)
    assists: Mapped[int | None] = mapped_column(Integer)
    saves: Mapped[int | None] = mapped_column(Integer)

    passes_total: Mapped[int | None] = mapped_column(Integer)
    passes_key: Mapped[int | None] = mapped_column(Integer)
    passes_accuracy: Mapped[int | None] = mapped_column(Integer)

    tackles_total: Mapped[int | None] = mapped_column(Integer)
    tackles_blocks: Mapped[int | None] = mapped_column(Integer)
    tackles_interceptions: Mapped[int | None] = mapped_column(Integer)
    duels_total: Mapped[int | None] = mapped_column(Integer)
    duels_won: Mapped[int | None] = mapped_column(Integer)
    dribbles_attempts: Mapped[int | None] = mapped_column(Integer)
    dribbles_success: Mapped[int | None] = mapped_column(Integer)
    fouls_drawn: Mapped[int | None] = mapped_column(Integer)
    fouls_committed: Mapped[int | None] = mapped_column(Integer)

    cards_yellow: Mapped[int | None] = mapped_column(Integer)
    cards_yellowred: Mapped[int | None] = mapped_column(Integer)
    cards_red: Mapped[int | None] = mapped_column(Integer)

    penalty_won: Mapped[int | None] = mapped_column(Integer)
    penalty_committed: Mapped[int | None] = mapped_column(Integer)
    penalty_scored: Mapped[int | None] = mapped_column(Integer)
    penalty_missed: Mapped[int | None] = mapped_column(Integer)
    penalty_saved: Mapped[int | None] = mapped_column(Integer)

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class Standing(Base):
    __tablename__ = "standings"
    __table_args__ = (
        UniqueConstraint(
            "league_id", "season", "team_id", name="uq_standings_league_season_team"
        ),
        Index("ix_standings_league_season_rank", "league_id", "season", "rank"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    league_id: Mapped[int] = mapped_column(ForeignKey("leagues.id"), index=True)
    season: Mapped[int] = mapped_column(Integer)
    rank: Mapped[int] = mapped_column(Integer)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    points: Mapped[int | None] = mapped_column(Integer)
    goals_diff: Mapped[int | None] = mapped_column(Integer)
    form: Mapped[str | None] = mapped_column(String(20))
    group_name: Mapped[str | None] = mapped_column(String(80))  # API `group` (reserved word)
    status: Mapped[str | None] = mapped_column(String(40))
    description: Mapped[str | None] = mapped_column(String(160))

    all_played: Mapped[int | None] = mapped_column(Integer)
    all_wins: Mapped[int | None] = mapped_column(Integer)
    all_draws: Mapped[int | None] = mapped_column(Integer)
    all_losses: Mapped[int | None] = mapped_column(Integer)
    all_goals_for: Mapped[int | None] = mapped_column(Integer)
    all_goals_against: Mapped[int | None] = mapped_column(Integer)

    home_played: Mapped[int | None] = mapped_column(Integer)
    home_wins: Mapped[int | None] = mapped_column(Integer)
    home_draws: Mapped[int | None] = mapped_column(Integer)
    home_losses: Mapped[int | None] = mapped_column(Integer)
    home_goals_for: Mapped[int | None] = mapped_column(Integer)
    home_goals_against: Mapped[int | None] = mapped_column(Integer)

    away_played: Mapped[int | None] = mapped_column(Integer)
    away_wins: Mapped[int | None] = mapped_column(Integer)
    away_draws: Mapped[int | None] = mapped_column(Integer)
    away_losses: Mapped[int | None] = mapped_column(Integer)
    away_goals_for: Mapped[int | None] = mapped_column(Integer)
    away_goals_against: Mapped[int | None] = mapped_column(Integer)

    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class Injury(Base):
    __tablename__ = "injuries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fixture_id: Mapped[int | None] = mapped_column(
        ForeignKey("fixtures.id", ondelete="CASCADE"), index=True
    )
    league_id: Mapped[int | None] = mapped_column(ForeignKey("leagues.id"))
    season: Mapped[int | None] = mapped_column(Integer)
    player_id: Mapped[int | None] = mapped_column(ForeignKey("players.id"), index=True)
    player_name: Mapped[str | None] = mapped_column(String(120))
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"), index=True)
    injury_type: Mapped[str | None] = mapped_column(String(40))
    reason: Mapped[str | None] = mapped_column(String(160))


class Transfer(Base):
    __tablename__ = "transfers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), unique=True)
    player_name: Mapped[str | None] = mapped_column(String(120))
    source_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    records: Mapped[list[dict] | None] = mapped_column(JSONType)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class HeadToHead(Base):
    """Pair→fixture index so H2H queries don't scan fixtures."""

    __tablename__ = "head_to_head"
    __table_args__ = (
        Index("ix_head_to_head_pair", "home_team_id", "away_team_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fixture_id: Mapped[int] = mapped_column(
        ForeignKey("fixtures.id", ondelete="CASCADE"), unique=True
    )
    home_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    away_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    played_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
