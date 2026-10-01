"""Analytics / ML tables. predictions is written by the V1 Poisson model (Phase 5);
the rest are V2 consumers created now per spec §12 so later phases need no migrations."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import (
    Base,
    JSONType,
    Numeric5_4,
    Numeric6_3,
    Numeric8_2,
    Numeric10_4,
    utcnow,
)


class EloRating(Base):
    __tablename__ = "elo_ratings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), index=True)
    league_id: Mapped[int | None] = mapped_column(ForeignKey("leagues.id"))
    season: Mapped[int | None] = mapped_column(Integer)
    fixture_id: Mapped[int | None] = mapped_column(ForeignKey("fixtures.id"))
    rating: Mapped[float] = mapped_column(Numeric8_2)
    rating_before: Mapped[float | None] = mapped_column(Numeric8_2)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TeamFeature(Base):
    __tablename__ = "features_team"
    __table_args__ = (
        UniqueConstraint(
            "team_id",
            "league_id",
            "season",
            "feature_version",
            name="uq_features_team_subject_version",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), index=True)
    league_id: Mapped[int] = mapped_column(ForeignKey("leagues.id"))
    season: Mapped[int] = mapped_column(Integer)
    feature_version: Mapped[str] = mapped_column(String(40))
    features: Mapped[dict[str, Any]] = mapped_column(JSONType)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PlayerFeature(Base):
    __tablename__ = "features_player"
    __table_args__ = (
        UniqueConstraint(
            "player_id",
            "league_id",
            "season",
            "feature_version",
            name="uq_features_player_subject_version",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"), index=True)
    league_id: Mapped[int | None] = mapped_column(ForeignKey("leagues.id"))
    season: Mapped[int] = mapped_column(Integer)
    feature_version: Mapped[str] = mapped_column(String(40))
    features: Mapped[dict[str, Any]] = mapped_column(JSONType)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (
        UniqueConstraint(
            "fixture_id", "model_version", name="uq_predictions_fixture_model"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fixture_id: Mapped[int] = mapped_column(ForeignKey("fixtures.id"), index=True)
    model_version: Mapped[str] = mapped_column(String(40))

    home_probability: Mapped[float | None] = mapped_column(Numeric5_4)
    draw_probability: Mapped[float | None] = mapped_column(Numeric5_4)
    away_probability: Mapped[float | None] = mapped_column(Numeric5_4)

    expected_home_goals: Mapped[float | None] = mapped_column(Numeric6_3)
    expected_away_goals: Mapped[float | None] = mapped_column(Numeric6_3)
    predicted_home_goals: Mapped[int | None] = mapped_column(Integer)
    predicted_away_goals: Mapped[int | None] = mapped_column(Integer)
    predicted_score: Mapped[str | None] = mapped_column(String(10))

    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    # Backfilled by the worker once the fixture finishes (spec §13).
    actual_result: Mapped[str | None] = mapped_column(String(10))  # home|draw|away
    actual_home_goals: Mapped[int | None] = mapped_column(Integer)
    actual_away_goals: Mapped[int | None] = mapped_column(Integer)


class ProviderPrediction(Base):
    """Raw API-Football /predictions payload, kept strictly separate from our
    model output (displayed as a labelled "External signal", never merged)."""

    __tablename__ = "provider_predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fixture_id: Mapped[int] = mapped_column(
        ForeignKey("fixtures.id", ondelete="CASCADE"), unique=True, index=True
    )
    payload: Mapped[dict[str, Any]] = mapped_column(JSONType)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PredictionRun(Base):
    __tablename__ = "prediction_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_version: Mapped[str] = mapped_column(String(40))
    feature_version: Mapped[str | None] = mapped_column(String(40))
    run_type: Mapped[str] = mapped_column(String(20))  # scheduled|on_demand|backfill
    params: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    fixtures_count: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="running")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)


class ModelMetric(Base):
    __tablename__ = "model_metrics"
    __table_args__ = (
        # natural key for the metrics job's idempotent upsert
        UniqueConstraint(
            "model_version", "league_id", "season", "metric", name="uq_model_metrics_version_scope_metric"
        ),
        Index("ix_model_metrics_model_metric", "model_version", "metric"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_version: Mapped[str] = mapped_column(String(40))
    league_id: Mapped[int | None] = mapped_column(ForeignKey("leagues.id"), index=True)
    season: Mapped[int | None] = mapped_column(Integer)
    feature_version: Mapped[str | None] = mapped_column(String(40))
    metric: Mapped[str] = mapped_column(String(40))  # accuracy|log_loss|brier|calibration_*
    value: Mapped[float] = mapped_column(Numeric10_4)
    window_start: Mapped[date | None] = mapped_column(Date)
    window_end: Mapped[date | None] = mapped_column(Date)
    sample_size: Mapped[int | None] = mapped_column(Integer)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class SimulationRun(Base):
    __tablename__ = "simulation_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    league_id: Mapped[int] = mapped_column(ForeignKey("leagues.id"))
    season: Mapped[int] = mapped_column(Integer)
    n_runs: Mapped[int] = mapped_column(Integer)
    seed: Mapped[int | None] = mapped_column(Integer)
    params: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    status: Mapped[str] = mapped_column(String(20), default="running")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SimulationResult(Base):
    __tablename__ = "simulation_results"
    __table_args__ = (
        UniqueConstraint("run_id", "team_id", "metric", name="uq_simulation_results_run_team_metric"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("simulation_runs.id", ondelete="CASCADE"), index=True
    )
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    metric: Mapped[str] = mapped_column(String(40))  # title|top4|top6|relegation|rank_mean|…
    value: Mapped[float] = mapped_column(Numeric10_4)


class AnalyticsReport(Base):
    __tablename__ = "analytics_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_type: Mapped[str] = mapped_column(String(40), index=True)  # player|team|match|league
    subject_id: Mapped[int] = mapped_column(Integer)
    subject_name: Mapped[str | None] = mapped_column(String(120))
    title: Mapped[str] = mapped_column(String(200))
    format: Mapped[str] = mapped_column(String(20))  # pdf|html|md|json
    content: Mapped[dict[str, Any] | None] = mapped_column(JSONType)
    content_text: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
