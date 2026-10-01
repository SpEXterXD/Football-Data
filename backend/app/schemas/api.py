"""Pydantic response models for the read API."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class SeasonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    year: int
    start_date: date | None = None
    end_date: date | None = None
    is_current: bool = False


class LeagueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    league_type: str | None = None
    country_name: str | None = None
    country_code: str | None = None
    logo: str | None = None
    coverage: dict[str, Any] | None = None
    seasons: list[SeasonOut] = []


class VenueOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str | None = None
    city: str | None = None
    country: str | None = None
    capacity: int | None = None
    surface: str | None = None


class TeamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str | None = None
    country: str | None = None
    founded: int | None = None
    national: bool = False
    logo: str | None = None
    venue: VenueOut | None = None


class PlayerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    firstname: str | None = None
    lastname: str | None = None
    age: int | None = None
    birth_date: date | None = None
    nationality: str | None = None
    height: str | None = None
    weight: str | None = None
    photo: str | None = None


class PlayerSeasonStatsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    team_id: int | None = None
    league_id: int | None = None
    season: int
    appearances: int | None = None
    lineups: int | None = None
    minutes: int | None = None
    position: str | None = None
    rating: float | None = None
    goals: int | None = None
    assists: int | None = None
    shots_total: int | None = None
    shots_on: int | None = None
    passes_total: int | None = None
    passes_key: int | None = None
    tackles_total: int | None = None
    duels_total: int | None = None
    duels_won: int | None = None
    cards_yellow: int | None = None
    cards_red: int | None = None


class FixtureTeamOut(BaseModel):
    id: int | None
    name: str | None
    logo: str | None = None
    winner: bool | None = None


class FixtureStatusOut(BaseModel):
    short: str | None = None
    long: str | None = None
    elapsed: int | None = None


class FixtureOut(BaseModel):
    id: int
    league_id: int | None
    season: int | None
    round: str | None
    date_utc: datetime | None
    status: FixtureStatusOut
    is_live: bool
    venue_name: str | None = None
    venue_city: str | None = None
    referee: str | None = None
    home_team: FixtureTeamOut
    away_team: FixtureTeamOut
    home_goals: int | None = None
    away_goals: int | None = None
    ht_home_goals: int | None = None
    ht_away_goals: int | None = None
    ft_home_goals: int | None = None
    ft_away_goals: int | None = None


class PagedOut(BaseModel):
    results: list[Any]
    page: int
    per_page: int
    total: int


class SearchHitOut(BaseModel):
    entity_type: str  # team|player|league|fixture
    id: int
    label: str
    detail: str | None = None


class HealthOut(BaseModel):
    status: str
    demo_mode: bool
    database: str
    redis: str
    version: str
