"""Application settings. Every external-system knob is an env-tunable."""

from __future__ import annotations

from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    app_name: str = "Football Intelligence API"
    app_version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "INFO"

    # Mode
    demo_mode: bool = True
    bootstrap_demo_on_startup: bool = True
    demo_data_dir: str = "demo_data/api-football"

    # Persistence
    database_url: str = "sqlite:///./dev-demo.db"

    # Cache
    redis_url: str = "redis://localhost:6379/0"
    cache_namespace: str = "af:v1"
    cache_disabled: bool = False

    # API-Football
    api_football_key: str = ""
    api_football_base_url: str = "https://v3.football.api-sports.io"
    # Free plan: 10 req/min (requests/day caps also apply). Raise for paid plans.
    api_football_rpm: int = 10
    api_football_timeout_seconds: float = 20.0
    api_football_max_retries: int = 3
    api_football_fixture_batch_size: int = 20  # max ids per `fixtures?ids=` request

    # Cache TTLs (seconds) per endpoint family; see docs/INGESTION.md
    cache_ttl_leagues: int = 86_400
    cache_ttl_teams: int = 86_400
    cache_ttl_players: int = 86_400
    cache_ttl_fixtures: int = 900
    cache_ttl_fixtures_live: int = 15
    cache_ttl_fixture_events: int = 60
    cache_ttl_fixture_statistics: int = 60
    cache_ttl_fixture_players: int = 60
    cache_ttl_fixture_lineups: int = 300
    cache_ttl_standings: int = 3_600
    cache_ttl_predictions: int = 3_600
    cache_ttl_injuries: int = 3_600
    cache_default_ttl: int = 600

    # Worker schedules (seconds)
    worker_schedules_enabled: bool = True
    sync_live_interval_seconds: int = 30
    sync_fixtures_interval_seconds: int = 900
    sync_standings_interval_seconds: int = 3_600

    # Retention (days). prediction_runs keep the latest run per fixture plus
    # everything newer than the window; sync_runs are pruned purely by age.
    prediction_runs_retention_days: int = 30
    sync_runs_retention_days: int = 90

    # Sync targets for scheduled jobs (demo league by default; set real league ids for live mode)
    target_league_ids_raw: str = Field(
        "9001",
        validation_alias=AliasChoices("target_league_ids", "target_league_ids_raw"),
    )
    target_season: int = 2026

    # API
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    api_pagination_default_per_page: int = 25
    api_pagination_max_per_page: int = 100

    @property
    def allowed_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def target_league_ids(self) -> list[int]:
        return [int(x) for x in self.target_league_ids_raw.split(",") if x.strip()]

    @property
    def api_football_configured(self) -> bool:
        return bool(self.api_football_key) and not self.demo_mode


@lru_cache
def get_settings() -> Settings:
    return Settings()
