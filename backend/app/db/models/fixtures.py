"""Fixtures and per-match detail tables."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONType, Numeric4_2, utcnow
from app.db.models.core_entities import Coach, Player, Team, Venue  # noqa: F401


class Fixture(Base):
    __tablename__ = "fixtures"
    __table_args__ = (
        Index("ix_fixtures_league_season_date", "league_id", "season", "date_utc"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)  # API-Football fixture id
    league_id: Mapped[int | None] = mapped_column(ForeignKey("leagues.id"), index=True)
    season: Mapped[int | None] = mapped_column(Integer)
    round: Mapped[str | None] = mapped_column(String(80))

    date_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    timestamp: Mapped[int | None] = mapped_column(Integer)

    status_short: Mapped[str | None] = mapped_column(String(10), index=True)
    status_long: Mapped[str | None] = mapped_column(String(40))
    status_elapsed: Mapped[int | None] = mapped_column(Integer)
    status_extra: Mapped[int | None] = mapped_column(Integer)
    # Derived, index-friendly flag for live polling; kept in sync by ingestion.
    is_live: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

    venue_id: Mapped[int | None] = mapped_column(ForeignKey("venues.id"))
    # Denormalized so match headers render even when the venue row is absent.
    venue_name: Mapped[str | None] = mapped_column(String(120))
    venue_city: Mapped[str | None] = mapped_column(String(120))
    referee: Mapped[str | None] = mapped_column(String(120))

    home_team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"), index=True)
    away_team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"), index=True)
    home_winner: Mapped[bool | None] = mapped_column(Boolean)
    away_winner: Mapped[bool | None] = mapped_column(Boolean)
    home_goals: Mapped[int | None] = mapped_column(Integer)
    away_goals: Mapped[int | None] = mapped_column(Integer)

    ht_home_goals: Mapped[int | None] = mapped_column(Integer)
    ht_away_goals: Mapped[int | None] = mapped_column(Integer)
    ft_home_goals: Mapped[int | None] = mapped_column(Integer)
    ft_away_goals: Mapped[int | None] = mapped_column(Integer)
    et_home_goals: Mapped[int | None] = mapped_column(Integer)
    et_away_goals: Mapped[int | None] = mapped_column(Integer)
    pen_home_goals: Mapped[int | None] = mapped_column(Integer)
    pen_away_goals: Mapped[int | None] = mapped_column(Integer)

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    home_team: Mapped[Team | None] = relationship(foreign_keys=[home_team_id])
    away_team: Mapped[Team | None] = relationship(foreign_keys=[away_team_id])


class FixtureEvent(Base):
    __tablename__ = "fixture_events"
    __table_args__ = (
        UniqueConstraint("fixture_id", "event_index", name="uq_fixture_events_fixture_index"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fixture_id: Mapped[int] = mapped_column(
        ForeignKey("fixtures.id", ondelete="CASCADE"), index=True
    )
    event_index: Mapped[int] = mapped_column(Integer)
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"))
    player_id: Mapped[int | None] = mapped_column(ForeignKey("players.id"), index=True)
    player_name: Mapped[str | None] = mapped_column(String(120))
    assist_id: Mapped[int | None] = mapped_column(ForeignKey("players.id"))
    assist_name: Mapped[str | None] = mapped_column(String(120))
    event_type: Mapped[str | None] = mapped_column(String(20))  # API `type`: Goal/Card/var/…
    detail: Mapped[str | None] = mapped_column(String(80))
    comments: Mapped[str | None] = mapped_column(String(160))
    time_elapsed: Mapped[int | None] = mapped_column(Integer)
    time_extra: Mapped[int | None] = mapped_column(Integer)


class FixtureLineup(Base):
    __tablename__ = "fixture_lineups"
    __table_args__ = (UniqueConstraint("fixture_id", "team_id", name="uq_fixture_lineups_fixture_team"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fixture_id: Mapped[int] = mapped_column(
        ForeignKey("fixtures.id", ondelete="CASCADE"), index=True
    )
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    formation: Mapped[str | None] = mapped_column(String(30))
    coach_id: Mapped[int | None] = mapped_column(ForeignKey("coaches.id"))
    colors: Mapped[dict[str, Any] | None] = mapped_column(JSONType)


class FixtureLineupPlayer(Base):
    __tablename__ = "fixture_lineup_players"
    __table_args__ = (
        UniqueConstraint(
            "fixture_id", "team_id", "player_id", name="uq_lineup_players_fixture_team_player"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fixture_id: Mapped[int] = mapped_column(
        ForeignKey("fixtures.id", ondelete="CASCADE"), index=True
    )
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    player_name: Mapped[str | None] = mapped_column(String(120))
    shirt_number: Mapped[int | None] = mapped_column(Integer)
    position: Mapped[str | None] = mapped_column(String(30))
    grid: Mapped[str | None] = mapped_column(String(30))
    is_starter: Mapped[bool] = mapped_column(Boolean, default=False)


class FixtureStatistic(Base):
    __tablename__ = "fixture_statistics"
    __table_args__ = (
        UniqueConstraint(
            "fixture_id", "team_id", "stat_type", name="uq_fixture_statistics_fixture_team_type"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fixture_id: Mapped[int] = mapped_column(
        ForeignKey("fixtures.id", ondelete="CASCADE"), index=True
    )
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    stat_type: Mapped[str] = mapped_column(String(60))
    # Kept as the API's string form ("58%", null, "10") — analytics parses on demand.
    stat_value: Mapped[str | None] = mapped_column(String(80))

    team: Mapped[Team | None] = relationship()


class FixturePlayerStatistic(Base):
    __tablename__ = "fixture_player_statistics"
    __table_args__ = (
        UniqueConstraint(
            "fixture_id", "team_id", "player_id", name="uq_fixture_players_fixture_team_player"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fixture_id: Mapped[int] = mapped_column(
        ForeignKey("fixtures.id", ondelete="CASCADE"), index=True
    )
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    player_name: Mapped[str | None] = mapped_column(String(120))

    minutes: Mapped[int | None] = mapped_column(Integer)
    position: Mapped[str | None] = mapped_column(String(30))
    is_captain: Mapped[bool] = mapped_column(Boolean, default=False)
    is_substitute: Mapped[bool] = mapped_column(Boolean, default=False)
    rating: Mapped[float | None] = mapped_column(Numeric4_2)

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
