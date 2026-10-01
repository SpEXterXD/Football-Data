from pathlib import Path

import pytest

from app.services.api_football.demo_client import DemoApiClient
from app.services.api_football.errors import DemoEndpointNotSupported

DEMO_DIR = Path(__file__).resolve().parents[2] / "demo_data" / "api-football"


@pytest.fixture(scope="module")
def demo():
    return DemoApiClient(DEMO_DIR)


def test_leagues_served(demo):
    payload = demo.get("leagues", {})
    assert payload["results"] >= 1
    league = payload["response"][0]["league"]
    assert league["id"] == 9001
    coverage = payload["response"][0]["seasons"][0]["coverage"]
    assert coverage["fixtures"]["events"] is True


def test_fixtures_live_filter(demo):
    payload = demo.get("fixtures", {"live": "all"})
    assert payload["results"] == 3
    for item in payload["response"]:
        assert item["fixture"]["status"]["short"] in ("1H", "HT", "2H")


def test_fixtures_by_id(demo):
    payload = demo.get("fixtures", {"id": "900001"})
    assert payload["results"] == 1
    assert payload["response"][0]["fixture"]["id"] == 900001


def test_fixtures_batch_ids(demo):
    payload = demo.get("fixtures", {"ids": "900001-900002"})
    assert payload["results"] == 2


def test_fixture_subresource_missing_fixture_is_empty(demo):
    payload = demo.get("fixtures/events", {"fixture": "999999"})
    assert payload["results"] == 0
    assert payload["response"] == []


def test_players_pagination(demo):
    page1 = demo.get("players", {"team": "9101", "page": "1"})
    assert page1["paging"]["current"] == 1
    assert len(page1["response"]) <= 20
    if page1["paging"]["total"] > 1:
        page2 = demo.get("players", {"team": "9101", "page": "2"})
        assert page2["paging"]["current"] == 2


def test_standings_shape(demo):
    payload = demo.get("standings", {"league": "9001", "season": "2026"})
    assert payload["results"] == 1
    rows = payload["response"][0]["league"]["standings"][0]
    assert len(rows) == 10
    assert rows[0]["rank"] == 1


def test_unknown_endpoint_raises(demo):
    with pytest.raises(DemoEndpointNotSupported):
        demo.get("odds", {"fixture": "1"})
