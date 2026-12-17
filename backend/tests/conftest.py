"""Pytest bootstrap: test environment must be configured before app imports."""

import os
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent
TEST_DB = BACKEND_DIR / ".pytest-app.db"

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["DEMO_MODE"] = "false"
os.environ["BOOTSTRAP_DEMO_ON_STARTUP"] = "false"
os.environ["LOG_LEVEL"] = "WARNING"
os.environ["WORKER_SCHEDULES_ENABLED"] = "false"

if TEST_DB.exists():
    TEST_DB.unlink()

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services.api_football.client import FootballDataProvider  # noqa: E402

FIXTURES_DIR = TESTS_DIR / "fixtures" / "api-football"


class StaticFakeClient(FootballDataProvider):
    """Serves canned API-Football envelopes from tests/fixtures/api-football."""

    def __init__(self, data_dir: Path = FIXTURES_DIR) -> None:

        self.data_dir = data_dir

    def _load(self, filename: str):
        import json

        with (self.data_dir / filename).open(encoding="utf-8") as fh:
            return json.load(fh)

    def get(self, path: str, params: dict | None = None) -> dict:
        params = params or {}
        path = path.strip("/")
        mapping = {
            "leagues": "leagues.json",
            "teams": "teams.json",
            "players": "players.json",
            "fixtures": "fixtures.json",
            "standings": "standings.json",
            "injuries": "injuries.json",
            "fixtures/events": "fixture_501_events.json",
            "fixtures/lineups": "fixture_501_lineups.json",
            "fixtures/statistics": "fixture_501_statistics.json",
            "fixtures/players": "fixture_501_players.json",
        }
        if path.startswith("predictions"):
            fixture_id = params.get("fixture", "504")
            response = self._load(f"predictions_fixture_{fixture_id}.json")
        elif path in mapping:
            response = self._load(mapping[path])
        elif path == "fixtures/headtohead":
            response = []
        else:
            raise AssertionError(f"StaticFakeClient does not serve /{path}")
        return {
            "get": path,
            "parameters": params,
            "errors": [],
            "results": len(response),
            "paging": {"current": 1, "total": 1},
            "response": response,
        }


@pytest.fixture()
def db_session():
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        yield session
    session.close()
    Base.metadata.drop_all(engine)


@pytest.fixture()
def fake_provider():
    return StaticFakeClient()


@pytest.fixture()
def client():
    """FastAPI TestClient with lifespan (demo bootstrap disabled in tests)."""
    Base.metadata.create_all(engine)
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
    Base.metadata.drop_all(engine)


@pytest.fixture()
def settings():
    return Settings(api_football_key="test-key", demo_mode=False, cache_disabled=True)


@pytest.fixture(scope="session", autouse=True)
def cleanup_test_db():
    yield
    from app.db.session import engine as app_engine

    app_engine.dispose()
    if TEST_DB.exists():
        try:
            TEST_DB.unlink()
        except PermissionError:
            pass
