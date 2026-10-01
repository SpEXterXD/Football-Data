"""Demo data provider: serves static JSON in the exact API-Football v3 envelope.

Zero network calls. The dataset is a deterministic, seeded, fictional world
(see `scripts/generate_demo_data.py`); this client filters it in memory by the
same parameters the live API accepts, so ingestion/DB/endpoint code paths are
identical between demo and live modes.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from app.core.logging import get_logger
from app.services.api_football.client import FootballDataProvider
from app.services.api_football.errors import DemoEndpointNotSupported

logger = get_logger(__name__)

LIVE_STATUSES = {"1H", "HT", "2H", "ET", "BT", "P", "LIVE"}
PLAYERS_PAGE_SIZE = 20


def _param_str(value: Any) -> str | None:
    if value is None:
        return None
    return str(value)


class DemoApiClient(FootballDataProvider):
    def __init__(self, data_dir: str | Path) -> None:
        self.data_dir = Path(data_dir)
        if not self.data_dir.exists():
            raise FileNotFoundError(
                f"Demo data directory not found: {self.data_dir.resolve()} — "
                "run `python -m scripts.generate_demo_data` first"
            )
        self._cache: dict[str, Any] = {}

    # ------------------------------------------------------------------ loading

    def _load(self, filename: str) -> Any | None:
        if filename not in self._cache:
            path = self.data_dir / filename
            if not path.exists():
                self._cache[filename] = None
            else:
                with path.open(encoding="utf-8") as fh:
                    self._cache[filename] = json.load(fh)
        return self._cache[filename]

    def _items(self, filename: str) -> list[dict]:
        data = self._load(filename)
        if data is None:
            return []
        if isinstance(data, list):
            return data
        return data.get("response", [])

    @staticmethod
    def _envelope(path: str, params: dict, response: list) -> dict[str, Any]:
        return {
            "get": path,
            "parameters": params,
            "errors": [],
            "results": len(response),
            "paging": {"current": 1, "total": 1},
            "response": response,
        }

    # -------------------------------------------------------------------- get()

    def get(self, path: str, params: dict | None = None) -> dict[str, Any]:
        clean: dict[str, str] = {
            k: _param_str(v) for k, v in (params or {}).items() if _param_str(v) is not None
        }
        path = path.strip("/")
        handler = self._ROUTES.get(path)
        if handler is None:
            raise DemoEndpointNotSupported(
                f"Demo dataset does not serve /{path} (endpoint unsupported in demo mode)"
            )
        return handler(self, clean)

    # ----------------------------------------------------------------- routes

    def _serve_leagues(self, params: dict[str, str]) -> dict[str, Any]:
        items = self._items("leagues.json")
        if "id" in params:
            items = [i for i in items if str(i["league"]["id"]) == params["id"]]
        if "name" in params:
            needle = params["name"].lower()
            items = [i for i in items if needle in i["league"]["name"].lower()]
        if "country" in params:
            items = [i for i in items if i["country"]["name"] == params["country"]]
        if "season" in params:
            items = [i for i in items if any(str(s["year"]) == params["season"] for s in i["seasons"])]
        return self._envelope("leagues", params, items)

    def _serve_teams(self, params: dict[str, str]) -> dict[str, Any]:
        items = self._items("teams.json")
        if "id" in params:
            items = [i for i in items if str(i["team"]["id"]) == params["id"]]
        if "search" in params:
            needle = params["search"].lower()
            items = [i for i in items if needle in i["team"]["name"].lower()]
        # league/season filters are a no-op: the demo world holds a single competition
        return self._envelope("teams", params, items)

    def _serve_players(self, params: dict[str, str]) -> dict[str, Any]:
        items = self._items("players.json")
        if "id" in params:
            items = [i for i in items if str(i["player"]["id"]) == params["id"]]
        if "team" in params:
            items = [
                i
                for i in items
                if any(str(s["team"]["id"]) == params["team"] for s in i.get("statistics", []))
            ]
        if "search" in params:
            needle = params["search"].lower()
            items = [i for i in items if needle in i["player"]["name"].lower()]
        items = sorted(items, key=lambda i: i["player"]["id"])
        page = max(1, int(params.get("page", "1") or 1))
        total_pages = max(1, math.ceil(len(items) / PLAYERS_PAGE_SIZE))
        page = min(page, total_pages)
        window = items[(page - 1) * PLAYERS_PAGE_SIZE : page * PLAYERS_PAGE_SIZE]
        envelope = self._envelope("players", params, window)
        envelope["paging"] = {"current": page, "total": total_pages}
        return envelope

    def _serve_fixtures(self, params: dict[str, str]) -> dict[str, Any]:
        items = self._items("fixtures.json")

        if "ids" in params:
            wanted = {x for x in params["ids"].split("-") if x}
            items = [i for i in items if str(i["fixture"]["id"]) in wanted]
            return self._envelope("fixtures", params, items)

        if "id" in params:
            items = [i for i in items if str(i["fixture"]["id"]) == params["id"]]
            return self._envelope("fixtures", params, items)

        if params.get("live"):
            items = [
                i
                for i in items
                if i["fixture"]["status"]["short"] in LIVE_STATUSES
                and (params["live"] == "all" or str(i["league"]["id"]) == params["live"])
            ]
            return self._envelope("fixtures", params, items)

        if "date" in params:
            items = [i for i in items if i["fixture"]["date"][:10] == params["date"]]

        if "team" in params:
            items = [
                i
                for i in items
                if str(i["teams"]["home"]["id"]) == params["team"]
                or str(i["teams"]["away"]["id"]) == params["team"]
            ]
        if "round" in params:
            items = [i for i in items if i["league"]["round"] == params["round"]]
        if "status" in params:
            statuses = {s.strip().upper() for s in params["status"].split("-") if s.strip()}
            items = [i for i in items if i["fixture"]["status"]["short"] in statuses]
        if "from" in params:
            items = [i for i in items if i["fixture"]["date"][:10] >= params["from"]]
        if "to" in params:
            items = [i for i in items if i["fixture"]["date"][:10] <= params["to"]]
        if "league" in params:
            items = [i for i in items if str(i["league"]["id"]) == params["league"]]
        if "season" in params:
            items = [i for i in items if str(i["league"]["season"]) == params["season"]]

        if "last" in params:
            items = [i for i in items if i["fixture"]["status"]["short"] == "FT"]
            items.sort(key=lambda i: i["fixture"]["date"], reverse=True)
            items = items[: int(params["last"])]
        elif "next" in params:
            items = [i for i in items if i["fixture"]["status"]["short"] == "NS"]
            items.sort(key=lambda i: i["fixture"]["date"])
            items = items[: int(params["next"])]
        else:
            items.sort(key=lambda i: i["fixture"]["date"])

        return self._envelope("fixtures", params, items)

    def _serve_fixture_subresource(self, resource: str, params: dict[str, str]) -> dict[str, Any]:
        fixture_id = params.get("fixture", "")
        items = self._items(f"fixture_{fixture_id}_{resource}.json")
        path = f"fixtures/{resource}"
        return self._envelope(path, params, items)

    def _serve_standings(self, params: dict[str, str]) -> dict[str, Any]:
        items = self._items("standings.json")
        if "league" in params:
            items = [i for i in items if str(i["league"]["id"]) == params["league"]]
        if "season" in params:
            items = [i for i in items if str(i["league"]["season"]) == params["season"]]
        return self._envelope("standings", params, items)

    def _serve_predictions(self, params: dict[str, str]) -> dict[str, Any]:
        fixture_id = params.get("fixture", "")
        items = self._items(f"predictions_fixture_{fixture_id}.json")
        return self._envelope("predictions", params, items)

    def _serve_injuries(self, params: dict[str, str]) -> dict[str, Any]:
        items = self._items("injuries.json")
        if "fixture" in params:
            items = [
                i for i in items
                if str(i.get("fixture", {}).get("id")) == params["fixture"]
            ]
        if "league" in params:
            items = [i for i in items if str(i.get("league", {}).get("id")) == params["league"]]
        if "season" in params:
            items = [i for i in items if str(i.get("league", {}).get("season")) == params["season"]]
        return self._envelope("injuries", params, items)

    def _serve_topscorers(self, params: dict[str, str]) -> dict[str, Any]:
        players = self._items("topscorers.json")
        if "league" in params:
            players = [
                p
                for p in players
                if any(str(s["league"]["id"]) == params["league"] for s in p.get("statistics", []))
            ]
        players = sorted(
            players,
            key=lambda p: max(
                (s["goals"]["total"] or 0) if s["goals"]["total"] is not None else 0
                for s in p.get("statistics", [])
            ),
            reverse=True,
        )
        return self._envelope("topscorers", params, players)

    def _serve_topassists(self, params: dict[str, str]) -> dict[str, Any]:
        players = self._items("topassists.json")
        if "league" in params:
            players = [
                p
                for p in players
                if any(str(s["league"]["id"]) == params["league"] for s in p.get("statistics", []))
            ]
        players = sorted(
            players,
            key=lambda p: max(
                (s["goals"]["assists"] or 0) if s["goals"]["assists"] is not None else 0
                for s in p.get("statistics", [])
            ),
            reverse=True,
        )
        return self._envelope("topassists", params, players)

    _ROUTES = {
        "leagues": _serve_leagues,
        "teams": _serve_teams,
        "players": _serve_players,
        "fixtures": _serve_fixtures,
        "fixtures/events": lambda self, p: DemoApiClient._serve_fixture_subresource(self, "events", p),
        "fixtures/lineups": lambda self, p: DemoApiClient._serve_fixture_subresource(self, "lineups", p),
        "fixtures/statistics": lambda self, p: DemoApiClient._serve_fixture_subresource(self, "statistics", p),
        "fixtures/players": lambda self, p: DemoApiClient._serve_fixture_subresource(self, "players", p),
        "standings": _serve_standings,
        "predictions": _serve_predictions,
        "injuries": _serve_injuries,
        "topscorers": _serve_topscorers,
        "topassists": _serve_topassists,
    }
