"""Generate the static demo dataset (backend/demo_data/api-football).

Deterministic (seeded) fictional world: one 10-team league ("Demo Super League"),
double round-robin (18 rounds / 90 fixtures), statuses computed relative to a
reference date — past rounds finished, the current round has live and upcoming
matches, later rounds are scheduled. Results, events, lineups, match statistics,
player statistics, standings, top-scorer lists, injuries and provider-shaped
predictions are all derived from the same simulation so they stay mutually
consistent. This is demo data only — it is never presented as real football data.

Usage: python -m scripts.generate_demo_data [--today YYYY-MM-DD] [--out DIR]
"""

from __future__ import annotations

import argparse
import json
import math
import random
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

SEED = 42
LEAGUE_ID = 9001
LEAGUE_NAME = "Demo Super League"
COUNTRY = "Demo Republic"
SEASON = 2026
ROUNDS = 18
KICKOFF_TIMES = [time(13, 0), time(15, 0), time(17, 0), time(19, 30), time(21, 45)]
FORMATIONS = ["4-3-3", "4-2-3-1", "3-5-2", "4-4-2"]
FIRST_NAMES = [
    "Adrian", "Ben", "Carlos", "Dmitri", "Elias", "Felix", "Gabriel", "Henrik", "Ivan",
    "Jonas", "Karl", "Liam", "Marco", "Nikola", "Oscar", "Pavel", "Quentin", "Rafael",
    "Stefan", "Tomas", "Umar", "Victor", "Wesley", "Xavier", "Yusuf", "Zoran",
]
LAST_NAMES = [
    "Anderson", "Bakker", "Costa", "Duarte", "Eriksen", "Fischer", "Gonzalez", "Hansen",
    "Iversen", "Jansen", "Keller", "Lindberg", "Moreno", "Novak", "Olsen", "Petrov",
    "Quintana", "Romero", "Sorensen", "Tavares", "Ubeda", "Vargas", "Weber", "Ximenes",
    "Yilmaz", "Zhang",
]
REFEREES = ["M. Alvesson", "R. Castellanos", "T. Bergkamp", "L. Okonkwo", "P. Vlasic"]
INJURY_REASONS = ["Hamstring Injury", "Knock", "Ankle Injury", "Illness", "Suspended"]

TEAMS = [
    # id, name, code, city, stadium, capacity, attack, defense, founded, color
    (9101, "Northbridge United", "NRU", "Northbridge", "Foundry Park", 41250, 78, 74, 1892, "#0f2f5c"),
    (9102, "Kingsport City", "KPC", "Kingsport", "Regent Arena", 55800, 82, 71, 1880, "#6ea8dc"),
    (9103, "Riverside Athletic", "RSA", "Riverside", "The Embankment", 30400, 70, 66, 1905, "#7c1e2e"),
    (9104, "Old Harbour FC", "OHA", "Old Harbour", "Quayside Ground", 22700, 62, 70, 1878, "#1c4f3c"),
    (9105, "Meridian SC", "MER", "Meridian", "Solaris Bowl", 38900, 74, 60, 1926, "#c8891a"),
    (9106, "Foxdale Wanderers", "FOX", "Foxdale", "The Burrow", 18900, 58, 62, 1919, "#3a3a3a"),
    (9107, "Elmsworth Town", "ELM", "Elmsworth", "Grove Lane", 26400, 66, 58, 1887, "#274e2f"),
    (9108, "Southgate Rovers", "SGR", "Southgate", "Vale Stadium", 33150, 72, 65, 1899, "#5a2a70"),
    (9109, "Westcliff Albion", "WCL", "Westcliff", "Cliffside Road", 24600, 60, 57, 1901, "#28506e"),
    (9110, "Ironvale FC", "IRV", "Ironvale", "The Foundry Oval", 21000, 55, 61, 1934, "#6e2d1e"),
]

LIVE_STATUSES = {"1H", "HT", "2H", "ET", "BT", "P", "LIVE"}


def poisson(lam: float, rng: random.Random) -> int:
    if lam <= 0:
        return 0
    threshold = math.exp(-lam)
    k, p = 0, 1.0
    while p > threshold:
        k += 1
        p *= rng.random()
    return k - 1


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


class DemoWorld:
    def __init__(self, reference_date: date) -> None:
        self.rng = random.Random(SEED)
        self.reference_date = reference_date
        # Rounds 1..18: round 6 lands on the reference date.
        self.round_dates = [reference_date - timedelta(days=7 * (5 - (i - 1))) for i in range(1, ROUNDS + 1)]
        self.coaches: dict[int, dict] = {}
        self.players: dict[int, dict] = {}
        self.teams_by_id = {t[0]: t for t in TEAMS}
        self._build_coaches()
        self._build_players()
        self.fixtures: list[dict] = []
        self.match_player_stats: dict[int, list[dict]] = {}
        self.match_events: dict[int, list[dict]] = {}
        self.match_lineups: dict[int, list[dict]] = {}
        self.match_team_stats: dict[int, list[dict]] = {}
        self._build_schedule()
        self._simulate_all()

    # --------------------------------------------------------------- entities

    def _build_coaches(self) -> None:
        for index, (team_id, *_rest) in enumerate(TEAMS):
            first = FIRST_NAMES[(index * 5 + 3) % len(FIRST_NAMES)]
            last = LAST_NAMES[(index * 9 + 2) % len(LAST_NAMES)]
            self.coaches[team_id] = {
                "id": 9500 + index,
                "name": f"{first} {last}",
                "firstname": first,
                "lastname": last,
                "age": 45 + (index * 3) % 18,
                "nationality": "Demo Republic",
                "photo": None,
                "career": [
                    {"team": {"id": team_id, "name": self.teams_by_id[team_id][1], "logo": None},
                     "start": f"{2018 + (index % 6)}-07-01", "end": None}
                ],
            }

    def _build_players(self) -> None:
        rng = self.rng
        player_id = 90001
        used_names: set[str] = set()
        for team_index, (team_id, _name, _code, _city, *_rest) in enumerate(TEAMS):
            team_attack, team_defense = TEAMS[team_index][6], TEAMS[team_index][7]
            quality = (team_attack + team_defense) / 2
            positions = [("G", 2), ("D", 6), ("M", 5), ("F", 5)]
            for position, count in positions:
                for _ in range(count):
                    while True:
                        first = FIRST_NAMES[rng.randrange(len(FIRST_NAMES))]
                        last = LAST_NAMES[rng.randrange(len(LAST_NAMES))]
                        full = f"{first} {last}"
                        if full not in used_names:
                            used_names.add(full)
                            break
                    age = rng.randint(18, 34)
                    self.players[player_id] = {
                        "id": player_id,
                        "team_id": team_id,
                        "name": full,
                        "firstname": first,
                        "lastname": last,
                        "age": age,
                        "birth": {
                            "date": f"{self.reference_date.year - age}-0{rng.randint(1, 9)}-{rng.randint(10, 28):02d}",
                            "place": TEAMS[team_index][3],
                            "country": "Demo Republic",
                        },
                        "nationality": "Demo Republic",
                        "height": f"{rng.randint(172, 195)} cm",
                        "weight": f"{rng.randint(66, 92)} kg",
                        "photo": None,
                        "position": position,
                        "number": 0,  # assigned below in squad order
                        "quality": clamp(quality + rng.gauss(0, 4), 52, 93),
                    }
                    player_id += 1
        # Squad numbers 1..18 in squad order per team.
        for team_id in self.teams_by_id:
            squad = [p for p in self.players.values() if p["team_id"] == team_id]
            for number, player in enumerate(sorted(squad, key=lambda p: p["id"]), start=1):
                player["number"] = number

    def _build_schedule(self) -> None:
        """Circle method double round-robin; round 6 is the reference date."""
        ids = [t[0] for t in TEAMS]
        half = len(ids) // 2
        rotation = ids[1:]
        fixtures: list[dict] = []
        fixture_id = 900001
        for round_number in range(1, ROUNDS + 1):
            pairing = [ids[0]] + rotation
            first_half = round_number <= ROUNDS // 2
            round_date = self.round_dates[round_number - 1]
            for match_index in range(half):
                home, away = pairing[match_index], pairing[-1 - match_index]
                if not first_half:
                    home, away = away, home
                fixtures.append(
                    {
                        "fixture_id": fixture_id,
                        "round": round_number,
                        "date": datetime.combine(
                            round_date, KICKOFF_TIMES[match_index], tzinfo=UTC
                        ),
                        "home": home,
                        "away": away,
                        "referee": REFEREES[(round_number + match_index) % len(REFEREES)],
                    }
                )
                fixture_id += 1
            rotation = rotation[1:] + rotation[:1]
        self.fixtures = fixtures

    # -------------------------------------------------------------- simulation

    def _expected_goals(self, home_id: int, away_id: int) -> tuple[float, float]:
        home, away = self.teams_by_id[home_id], self.teams_by_id[away_id]
        home_attack, home_defense = home[6], home[7]
        away_attack, away_defense = away[6], away[7]
        league_avg_home, league_avg_away, avg_defense = 1.42, 1.14, 66.0
        expected_home = league_avg_home * (home_attack / 66.0) * (avg_defense / away_defense) * 1.06
        expected_away = league_avg_away * (away_attack / 66.0) * (avg_defense / home_defense)
        return expected_home, expected_away

    def _status_for(self, fixture: dict) -> str:
        match_date = fixture["date"].date()
        kickoff_order = [t for t in KICKOFF_TIMES].index(fixture["date"].time())
        if match_date < self.reference_date:
            return "FT"
        if match_date > self.reference_date:
            return "NS"
        # Matchday: static frozen live state (documented in docs/INGESTION.md).
        return ["1H", "HT", "2H", "NS", "NS"][kickoff_order]

    def _simulate_all(self) -> None:
        for fixture in self.fixtures:
            status = self._status_for(fixture)
            fixture["status"] = status
            if status in {"FT", "1H", "HT", "2H"}:
                self._simulate_match(fixture)
            if status == "FT":
                self._record_result(fixture)

    def _squad(self, team_id: int) -> list[dict]:
        return sorted(
            (p for p in self.players.values() if p["team_id"] == team_id),
            key=lambda p: p["id"],
        )

    def _pick_lineup(self, team_id: int) -> tuple[dict, list[dict], list[dict], str]:
        """Returns (formation, starters, bench, gridmap-ready structure)."""
        squad = self._squad(team_id)
        goalkeepers = sorted((p for p in squad if p["position"] == "G"), key=lambda p: -p["quality"])
        defenders = sorted((p for p in squad if p["position"] == "D"), key=lambda p: -p["quality"])
        midfielders = sorted((p for p in squad if p["position"] == "M"), key=lambda p: -p["quality"])
        forwards = sorted((p for p in squad if p["position"] == "F"), key=lambda p: -p["quality"])
        formation = FORMATIONS[(team_id + self.rng.randrange(4)) % len(FORMATIONS)]
        df_count, fw_count = FORMATION_SHAPE[formation]
        mf_count = 10 - df_count - fw_count
        starters = goalkeepers[:1] + defenders[:df_count] + midfielders[:mf_count] + forwards[:fw_count]
        starter_ids = {p["id"] for p in starters}
        bench = [p for p in squad if p["id"] not in starter_ids]
        # Reorder starters into formation rows for grids.
        rows = [goalkeepers[:1], defenders[:df_count], midfielders[:mf_count], forwards[:fw_count]]
        grids: dict[int, str] = {}
        for row_number, row in enumerate(rows, start=1):
            for column, player in enumerate(row, start=1):
                grids[player["id"]] = f"{row_number}:{column}"
        return formation, starters, bench, grids

    def _simulate_match(self, fixture: dict) -> None:
        rng = self.rng
        status = fixture["status"]
        home_id, away_id = fixture["home"], fixture["away"]
        expected_home, expected_away = self._expected_goals(home_id, away_id)

        if status == "1H":  # early in the first half
            elapsed, scale = 12, 12 / 90.0
        elif status == "HT":
            elapsed, scale = 45, 45 / 90.0
        elif status == "2H":
            elapsed, scale = 63, 63 / 90.0
        else:
            elapsed, scale = 90, 1.0

        goals_by_team = {
            home_id: poisson(expected_home * scale, rng),
            away_id: poisson(expected_away * scale, rng),
        }
        conceded_by_team = {home_id: goals_by_team[away_id], away_id: goals_by_team[home_id]}

        # Team shot plans drive both team-level stats and goalkeeper saves.
        shot_plan: dict[int, dict] = {}
        for team_id, exp in ((home_id, expected_home), (away_id, expected_away)):
            shots = max(1, poisson(exp * 6.5 * scale, rng) + rng.randint(2, 6))
            on_goal = max(
                goals_by_team[team_id], min(shots, int(shots * rng.uniform(0.32, 0.48)))
            )
            shot_plan[team_id] = {"shots": shots, "on_goal": on_goal}

        lineups: dict[int, tuple[dict, list[dict], list[dict], dict]] = {}
        for team_id in (home_id, away_id):
            lineups[team_id] = self._pick_lineup(team_id)

        events: list[dict] = []
        player_stats: dict[tuple[int, int], dict] = {}

        # Goal events, weighted toward attackers with higher quality.
        def scorer_pool(team_id: int) -> list[tuple[dict, float]]:
            pool = []
            for player in self._squad(team_id):
                weight = {"F": 6.0, "M": 3.0, "D": 0.6, "G": 0.05}[player["position"]]
                pool.append((player, weight * (player["quality"] / 70.0)))
            return pool

        def weighted_pick(pool: list[tuple[dict, float]], exclude: set[int]) -> dict:
            candidates = [(p, w) for p, w in pool if p["id"] not in exclude]
            total = sum(w for _p, w in candidates)
            roll = rng.random() * total
            for player, weight in candidates:
                roll -= weight
                if roll <= 0:
                    return player
            return candidates[-1][0]

        def add_goals(team_id: int, count: int) -> None:
            pool = scorer_pool(team_id)
            for _ in range(count):
                minute = rng.randint(2, max(2, min(90, elapsed)))
                scorer = weighted_pick(pool, set())
                assist = weighted_pick(pool, {scorer["id"]}) if rng.random() < 0.68 else None
                events.append(
                    {
                        "time": {"elapsed": minute, "extra": None},
                        "team": {"id": team_id, "name": self.teams_by_id[team_id][1], "logo": None},
                        "player": {"id": scorer["id"], "name": scorer["name"]},
                        "assist": {"id": assist["id"], "name": assist["name"]} if assist else {"id": None, "name": None},
                        "type": "Goal",
                        "detail": "Normal Goal",
                        "comments": None,
                    }
                )

        add_goals(home_id, goals_by_team[home_id])
        add_goals(away_id, goals_by_team[away_id])

        # Halftime score = goals in the first 45 minutes (for FT/2H statuses).
        first_half = {home_id: 0, away_id: 0}
        for event in events:
            if event["type"] == "Goal" and (event["time"]["elapsed"] or 0) <= 45:
                first_half[event["team"]["id"]] += 1

        # Cards and substitutions for finished matches (and early cards for live ones).
        for team_id in (home_id, away_id):
            _formation, starters, bench, _grids = lineups[team_id]
            card_pool = [p for p in starters if p["position"] in ("D", "M")] or starters
            for _ in range(rng.randint(0, 4)):
                minute = rng.randint(8, max(9, min(90, elapsed)))
                player = self.rng.choice(card_pool)
                events.append(
                    {
                        "time": {"elapsed": minute, "extra": None},
                        "team": {"id": team_id, "name": self.teams_by_id[team_id][1], "logo": None},
                        "player": {"id": player["id"], "name": player["name"]},
                        "assist": {"id": None, "name": None},
                        "type": "Card",
                        "detail": "Yellow Card",
                        "comments": None,
                    }
                )
            if status == "FT" and rng.random() < 0.06:
                player = self.rng.choice(card_pool)
                events.append(
                    {
                        "time": {"elapsed": rng.randint(35, 85), "extra": None},
                        "team": {"id": team_id, "name": self.teams_by_id[team_id][1], "logo": None},
                        "player": {"id": player["id"], "name": player["name"]},
                        "assist": {"id": None, "name": None},
                        "type": "Card",
                        "detail": "Red Card",
                        "comments": None,
                    }
                )
            if status == "FT":
                outfield_bench = [p for p in bench if p["position"] != "G"]
                rng.shuffle(outfield_bench)
                for sub_in in outfield_bench[:3]:
                    minute = rng.randint(55, 85)
                    outgoing = self.rng.choice(starters)
                    events.append(
                        {
                            "time": {"elapsed": minute, "extra": None},
                            "team": {"id": team_id, "name": self.teams_by_id[team_id][1], "logo": None},
                            "player": {"id": sub_in["id"], "name": sub_in["name"]},
                            "assist": {"id": outgoing["id"], "name": outgoing["name"]},
                            "type": "subst",
                            "detail": f"Substitution {minute}",
                            "comments": None,
                        }
                    )

        events.sort(key=lambda e: (e["time"]["elapsed"], e["time"]["extra"] or 0))
        self.match_events[fixture["fixture_id"]] = events

        # Per-player match statistics consistent with events.
        cards_by_player = {
            e["player"]["id"]: e["detail"] for e in events if e["type"] == "Card"
        }
        subs_in = {e["player"]["id"]: e["time"]["elapsed"] for e in events if e["type"] == "subst"}
        subbed_off = {e["assist"]["id"]: e["time"]["elapsed"] for e in events if e["type"] == "subst"}

        for team_id in (home_id, away_id):
            _formation, starters, bench, _grids = lineups[team_id]
            team_goals = goals_by_team[team_id]
            team_conceded = conceded_by_team[team_id]
            result_bonus = (
                0.3 if team_goals > team_conceded else (-0.25 if team_goals < team_conceded else 0.0)
            ) if status == "FT" else 0.0
            opponent_on_goal = shot_plan[
                home_id if team_id == away_id else away_id
            ]["on_goal"]
            gk_saves = max(0, opponent_on_goal - conceded_by_team[team_id])
            captain_id = max(
                (p["id"] for p in starters if p["position"] != "G"),
                key=lambda pid: next(p["quality"] for p in starters if p["id"] == pid),
            )
            for player in starters:
                minutes = min(elapsed, 90)
                if status == "FT" and player["id"] in subbed_off:
                    minutes = subbed_off[player["id"]]
                rating = 6.5 + result_bonus + rng.uniform(-0.45, 0.45)
                stats = {
                    "minutes": minutes,
                    "position": player["position"],
                    "is_captain": player["id"] == captain_id,
                    "is_substitute": False,
                    "shots_total": 0,
                    "shots_on": 0,
                    "goals": 0,
                    "conceded": team_conceded if player["position"] == "G" else None,
                    "assists": 0,
                    "saves": None,
                    "passes_total": None,
                    "passes_key": None,
                    "passes_accuracy": None,
                    "tackles_total": None,
                    "tackles_blocks": None,
                    "tackles_interceptions": None,
                    "duels_total": None,
                    "duels_won": None,
                    "dribbles_attempts": None,
                    "dribbles_success": None,
                    "fouls_drawn": None,
                    "fouls_committed": None,
                    "cards_yellow": 0,
                    "cards_yellowred": 0,
                    "cards_red": 0,
                    "penalty_won": 0,
                    "penalty_committed": 0,
                    "penalty_scored": 0,
                    "penalty_missed": 0,
                    "penalty_saved": 0,
                }
                if player["position"] == "G":
                    stats["saves"] = gk_saves
                    rating += gk_saves * 0.08 - team_conceded * 0.25
                else:
                    shot_lambda = {"F": 2.0, "M": 1.1, "D": 0.3}[player["position"]]
                    stats["shots_total"] = poisson(shot_lambda, rng)
                    stats["shots_on"] = max(0, int(stats["shots_total"] * rng.uniform(0.3, 0.55)))
                    stats["passes_total"] = int(
                        {"D": 48, "M": 52, "F": 26}[player["position"]] * rng.uniform(0.75, 1.25)
                    )
                    stats["passes_accuracy"] = rng.randint(64, 92)
                    stats["passes_key"] = poisson({"F": 1.0, "M": 1.8, "D": 0.3}[player["position"]], rng)
                    stats["tackles_total"] = poisson({"D": 2.6, "M": 2.2, "F": 0.5}[player["position"]], rng)
                    stats["tackles_blocks"] = poisson({"D": 0.9, "M": 0.5, "F": 0.1}[player["position"]], rng)
                    stats["tackles_interceptions"] = poisson({"D": 1.4, "M": 1.0, "F": 0.2}[player["position"]], rng)
                    stats["duels_total"] = int(rng.uniform(4, 14))
                    stats["duels_won"] = int(stats["duels_total"] * rng.uniform(0.4, 0.7))
                    stats["dribbles_attempts"] = poisson({"F": 2.4, "M": 1.6, "D": 0.3}[player["position"]], rng)
                    stats["dribbles_success"] = int(stats["dribbles_attempts"] * rng.uniform(0.3, 0.7))
                    stats["fouls_drawn"] = poisson(1.2, rng)
                    stats["fouls_committed"] = poisson(1.1, rng)
                card = cards_by_player.get(player["id"])
                if card == "Yellow Card":
                    stats["cards_yellow"] = 1
                    rating -= 0.15
                elif card == "Red Card":
                    stats["cards_red"] = 1
                    rating -= 0.8
                stats["rating"] = round(clamp(rating, 4.2, 9.6), 1)
                player_stats[(team_id, player["id"])] = stats
            for player in bench:
                if status == "FT" and player["id"] in subs_in:
                    minutes = 90 - subs_in[player["id"]]
                    rating = 6.4 + result_bonus + rng.uniform(-0.4, 0.4)
                    shots_total = poisson(0.7, rng)
                    duels_total = int(rng.uniform(2, 7))
                    dribbles_attempts = poisson(1.0, rng)
                    stats = dict(
                        minutes=minutes,
                        position=player["position"],
                        is_captain=False,
                        is_substitute=True,
                        shots_total=shots_total,
                        shots_on=max(0, int(shots_total * rng.uniform(0.2, 0.6))),
                        goals=0,
                        conceded=None,
                        assists=0,
                        saves=None,
                        passes_total=poisson(18, rng),
                        passes_key=poisson(0.6, rng),
                        passes_accuracy=rng.randint(60, 90),
                        tackles_total=poisson(0.8, rng),
                        tackles_blocks=0,
                        tackles_interceptions=poisson(0.4, rng),
                        duels_total=duels_total,
                        duels_won=int(duels_total * rng.uniform(0.3, 0.7)),
                        dribbles_attempts=dribbles_attempts,
                        dribbles_success=int(dribbles_attempts * rng.uniform(0.2, 0.7)),
                        fouls_drawn=poisson(0.6, rng),
                        fouls_committed=poisson(0.6, rng),
                        cards_yellow=0,
                        cards_yellowred=0,
                        cards_red=0,
                        penalty_won=0,
                        penalty_committed=0,
                        penalty_scored=0,
                        penalty_missed=0,
                        penalty_saved=0,
                    )
                    stats["rating"] = round(clamp(rating, 4.5, 9.0), 1)
                    player_stats[(team_id, player["id"])] = stats

        # Attribute goals/assists to player stats from the event list.
        for event in events:
            if event["type"] == "Goal":
                key = (event["team"]["id"], event["player"]["id"])
                if key in player_stats:
                    player_stats[key]["goals"] += 1
                    player_stats[key]["rating"] = round(clamp(player_stats[key]["rating"] + 0.55, 4.2, 9.8), 1)
                if event["assist"]["id"]:
                    akey = (event["team"]["id"], event["assist"]["id"])
                    if akey in player_stats:
                        player_stats[akey]["assists"] += 1
                        player_stats[akey]["rating"] = round(clamp(player_stats[akey]["rating"] + 0.35, 4.2, 9.8), 1)

        self.match_player_stats[fixture["fixture_id"]] = [
            {"team_id": tid, "player_id": pid, **stats} for (tid, pid), stats in player_stats.items()
        ]
        self.match_lineups[fixture["fixture_id"]] = [
            {
                "team_id": team_id,
                "coach_id": self.coaches[team_id]["id"],
                "formation": lineups[team_id][0],
                "starters": lineups[team_id][1],
                "bench": lineups[team_id][2],
                "grids": lineups[team_id][3],
            }
            for team_id in (home_id, away_id)
        ]
        fixture["home_goals"] = goals_by_team[home_id] if status != "NS" else None
        fixture["away_goals"] = goals_by_team[away_id] if status != "NS" else None
        fixture["ht_home_goals"] = first_half[home_id] if status in ("FT", "2H") else None
        fixture["ht_away_goals"] = first_half[away_id] if status in ("FT", "2H") else None
        fixture["ft_home_goals"] = goals_by_team[home_id] if status == "FT" else None
        fixture["ft_away_goals"] = goals_by_team[away_id] if status == "FT" else None
        fixture["elapsed"] = elapsed
        self.match_team_stats[fixture["fixture_id"]] = self._team_match_stats(
            fixture, expected_home, expected_away, shot_plan, goals_by_team, elapsed
        )

    def _team_match_stats(self, fixture, expected_home, expected_away, shot_plan, goals_by_team, elapsed):
        rng = self.rng
        home, away = self.teams_by_id[fixture["home"]], self.teams_by_id[fixture["away"]]
        possession_home = int(round(clamp(50 + (home[6] - away[6]) * 0.8 + rng.uniform(-6, 6), 28, 72)))
        events = self.match_events[fixture["fixture_id"]]
        rows = []
        for team_id, opponent_id, exp in (
            (fixture["home"], fixture["away"], expected_home),
            (fixture["away"], fixture["home"], expected_away),
        ):
            plan = shot_plan[team_id]
            shots, on_goal = plan["shots"], plan["on_goal"]
            blocked = max(0, min(shots - on_goal, int(shots * rng.uniform(0.1, 0.25))))
            off_goal = max(0, shots - on_goal - blocked)
            possession = possession_home if team_id == fixture["home"] else 100 - possession_home
            passes = int(rng.uniform(340, 640) * possession / 50)
            accuracy = rng.randint(68, 90)
            gk_saves = max(0, shot_plan[opponent_id]["on_goal"] - goals_by_team[opponent_id])
            rows.append(
                {
                    "team_id": team_id,
                    "stats": [
                        {"type": "Ball Possession", "value": f"{possession}%"},
                        {"type": "Expected Goals", "value": f"{exp * (elapsed / 90.0):.2f}"},
                        {"type": "Total Shots", "value": str(shots)},
                        {"type": "Shots on Goal", "value": str(on_goal)},
                        {"type": "Shots off Goal", "value": str(off_goal)},
                        {"type": "Blocked Shots", "value": str(blocked)},
                        {"type": "Shots inside box", "value": str(int(shots * rng.uniform(0.35, 0.6)))},
                        {"type": "Shots outside box", "value": str(int(shots * rng.uniform(0.2, 0.45)))},
                        {"type": "Fouls", "value": str(poisson(11, rng) + 2)},
                        {"type": "Corner Kicks", "value": str(poisson(4.5, rng))},
                        {"type": "Offsides", "value": str(poisson(1.5, rng))},
                        {"type": "Yellow Cards", "value": str(sum(1 for e in events if e["team"]["id"] == team_id and e["detail"] == "Yellow Card"))},
                        {"type": "Red Cards", "value": str(sum(1 for e in events if e["team"]["id"] == team_id and e["detail"] == "Red Card"))},
                        {"type": "Goalkeeper Saves", "value": str(gk_saves)},
                        {"type": "Total passes", "value": str(passes)},
                        {"type": "Passes accurate", "value": str(int(passes * accuracy / 100))},
                        {"type": "Passes %", "value": f"{accuracy}%"},
                    ],
                }
            )
        return rows

    def _record_result(self, fixture: dict) -> None:
        home_goals = fixture["ft_home_goals"]
        away_goals = fixture["ft_away_goals"]
        fixture["home_winner"] = home_goals > away_goals
        fixture["away_winner"] = away_goals > home_goals

    # ------------------------------------------------------------- aggregates

    def season_player_stats(self) -> dict[int, dict]:
        totals: dict[int, dict] = {}
        for fixture in self.fixtures:
            if fixture["status"] != "FT":
                continue
            for row in self.match_player_stats[fixture["fixture_id"]]:
                player = self.players[row["player_id"]]
                bucket = totals.setdefault(
                    row["player_id"],
                    {
                        "appearances": 0,
                        "lineups": 0,
                        "minutes": 0,
                        "rating_sum": 0.0,
                        "rating_count": 0,
                        "goals": 0,
                        "assists": 0,
                        "saves": 0,
                        "conceded": 0,
                        "shots_total": 0,
                        "shots_on": 0,
                        "passes_total": 0,
                        "passes_accurate": 0,
                        "passes_attempted": 0,
                        "passes_key": 0,
                        "tackles_total": 0,
                        "tackles_blocks": 0,
                        "tackles_interceptions": 0,
                        "duels_total": 0,
                        "duels_won": 0,
                        "dribbles_attempts": 0,
                        "dribbles_success": 0,
                        "fouls_drawn": 0,
                        "fouls_committed": 0,
                        "cards_yellow": 0,
                        "cards_yellowred": 0,
                        "cards_red": 0,
                    },
                )
                b = bucket
                b["appearances"] += 1
                b["lineups"] += 0 if row["is_substitute"] else 1
                b["minutes"] += row["minutes"] or 0
                if row["rating"] is not None:
                    b["rating_sum"] += float(row["rating"])
                    b["rating_count"] += 1
                for field in (
                    "goals", "assists", "saves", "shots_total", "shots_on",
                    "passes_total", "passes_key", "tackles_total", "tackles_blocks",
                    "tackles_interceptions", "duels_total", "duels_won",
                    "dribbles_attempts", "dribbles_success", "fouls_drawn",
                    "fouls_committed", "cards_yellow", "cards_yellowred", "cards_red",
                ):
                    if row.get(field) is not None:
                        b[field] += row[field]
                if row.get("conceded") is not None:
                    b["conceded"] += row["conceded"]
                if row.get("passes_total") and row.get("passes_accuracy"):
                    b["passes_accurate"] += int(round(row["passes_total"] * row["passes_accuracy"] / 100))
                    b["passes_attempted"] += row["passes_total"]
                _ = player
        return totals

    def standings_rows(self) -> list[dict]:
        table: dict[int, dict] = {
            team_id: {
                "team_id": team_id, "played": 0, "wins": 0, "draws": 0, "losses": 0,
                "goals_for": 0, "goals_against": 0,
                "home": {"played": 0, "wins": 0, "draws": 0, "losses": 0, "gf": 0, "ga": 0},
                "away": {"played": 0, "wins": 0, "draws": 0, "losses": 0, "gf": 0, "ga": 0},
                "results": [],
            }
            for team_id in self.teams_by_id
        }
        finished = [f for f in self.fixtures if f["status"] == "FT"]
        finished.sort(key=lambda f: f["date"])
        for f in finished:
            hg, ag = f["ft_home_goals"], f["ft_away_goals"]
            home, away = table[f["home"]], table[f["away"]]
            for row, gf, ga, venue in ((home, hg, ag, "home"), (away, ag, hg, "away")):
                row["played"] += 1
                row["goals_for"] += gf
                row["goals_against"] += ga
                v = row[venue]
                v["played"] += 1
                v["gf"] += gf
                v["ga"] += ga
                if gf > ga:
                    row["wins"] += 1
                    v["wins"] += 1
                    row["results"].append("W")
                elif gf < ga:
                    row["losses"] += 1
                    v["losses"] += 1
                    row["results"].append("L")
                else:
                    row["draws"] += 1
                    v["draws"] += 1
                    row["results"].append("D")
        rows = []
        for row in table.values():
            row["points"] = row["wins"] * 3 + row["draws"]
            row["goals_diff"] = row["goals_for"] - row["goals_against"]
            row["form"] = "".join(row["results"][-5:])
            rows.append(row)
        rows.sort(key=lambda r: (-r["points"], -r["goals_diff"], -r["goals_for"], self.teams_by_id[r["team_id"]][1]))
        for rank, row in enumerate(rows, start=1):
            row["rank"] = rank
        return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate the demo dataset")
    parser.add_argument("--today", type=str, default=date.today().isoformat())
    parser.add_argument("--out", type=str, default=str(Path(__file__).resolve().parent.parent / "demo_data" / "api-football"))
    args = parser.parse_args()

    reference_date = date.fromisoformat(args.today)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    world = DemoWorld(reference_date)

    def dump(filename: str, payload) -> None:
        with (out_dir / filename).open("w", encoding="utf-8") as fh:
            json.dump(payload, fh, separators=(",", ":"))

    coverage = {
        "fixtures": {"events": True, "lineups": True, "statistics_fixtures": True,
                     "statistics_players": True, "players": True, "projects": []},
        "standings": True,
        "players": True,
        "top_scorers": True,
        "top_assists": True,
        "top_cards": True,
        "injuries": True,
        "predictions": True,
        "odds": False,
    }
    leagues = [
        {
            "league": {"id": LEAGUE_ID, "name": LEAGUE_NAME, "type": "League", "logo": None},
            "country": {"name": COUNTRY, "code": "DM", "flag": None},
            "seasons": [
                {
                    "year": SEASON,
                    "start": (world.round_dates[0] - timedelta(days=12)).isoformat(),
                    "end": (world.round_dates[-1] + timedelta(days=14)).isoformat(),
                    "current": True,
                    "coverage": coverage,
                }
            ],
        }
    ]
    dump("leagues.json", leagues)

    teams = []
    for (team_id, name, code, city, stadium, capacity, _a, _d, founded, _color) in TEAMS:
        teams.append(
            {
                "team": {"id": team_id, "name": name, "code": code, "country": COUNTRY,
                         "founded": founded, "national": False, "logo": None},
                "venue": {"id": team_id + 400, "name": stadium, "address": f"1 {stadium} Way",
                          "city": city, "country": COUNTRY, "capacity": capacity,
                          "surface": "grass", "image": None},
            }
        )
    dump("teams.json", teams)

    fixtures_response = []
    fixture_meta: dict[int, dict] = {}
    for f in world.fixtures:
        status_short = f["status"]
        status_long = {
            "FT": "Match Finished", "NS": "Not Started", "1H": "First Half",
            "HT": "Halftime", "2H": "Second Half",
        }[status_short]
        venue = f["home"] + 400

        def team_name(tid: int) -> str:
            return world.teams_by_id[tid][1]

        home_name, away_name = team_name(f["home"]), team_name(f["away"])
        winner_home = f.get("home_winner")
        winner_away = f.get("away_winner")
        if status_short in LIVE_STATUSES:
            winner_home = winner_away = None
        item = {
            "fixture": {
                "id": f["fixture_id"],
                "referee": f["referee"],
                "timezone": "UTC",
                "date": f["date"].isoformat(),
                "timestamp": int(f["date"].timestamp()),
                "periods": {"first": None, "second": None},
                "venue": {"id": venue, "name": world.teams_by_id[f["home"]][4], "city": world.teams_by_id[f["home"]][3]},
                "status": {
                    "long": status_long,
                    "short": status_short,
                    "elapsed": f.get("elapsed") if status_short in LIVE_STATUSES else (90 if status_short == "FT" else None),
                    "extra": None,
                },
            },
            "league": {"id": LEAGUE_ID, "name": LEAGUE_NAME, "country": COUNTRY, "logo": None,
                       "flag": None, "season": SEASON, "round": f"Regular Season - {f['round']}"},
            "teams": {
                "home": {"id": f["home"], "name": home_name, "logo": None, "winner": winner_home},
                "away": {"id": f["away"], "name": away_name, "logo": None, "winner": winner_away},
            },
            "goals": {"home": f.get("home_goals"), "away": f.get("away_goals")},
            "score": {
                "halftime": {"home": f.get("ht_home_goals"), "away": f.get("ht_away_goals")},
                "fulltime": {"home": f.get("ft_home_goals"), "away": f.get("ft_away_goals")},
                "extratime": {"home": None, "away": None},
                "penalty": {"home": None, "away": None},
            },
        }
        fixtures_response.append(item)
        fixture_meta[f["fixture_id"]] = {"round": f["round"], "date": f["date"].isoformat(),
                                         "status": status_short}
    dump("fixtures.json", fixtures_response)

    # Per-fixture detail files for every played/live fixture.
    detailed = [f for f in world.fixtures if f["status"] in LIVE_STATUSES | {"FT"}]
    for f in detailed:
        fixture_id = f["fixture_id"]
        dump(f"fixture_{fixture_id}_events.json", world.match_events[fixture_id])

        lineups = []
        colors = {"player": {"primary": "#1f2a3a", "number": "#ffffff", "border": "#101820"},
                  "goalkeeper": {"primary": "#222a1f", "number": "#ffffff", "border": "#12160e"}}
        for entry in world.match_lineups[fixture_id]:
            team_id = entry["team_id"]
            coach = world.coaches[team_id]
            lineups.append(
                {
                    "team": {"id": team_id, "name": world.teams_by_id[team_id][1], "logo": None, "colors": colors},
                    "coach": {"id": coach["id"], "name": coach["name"], "photo": None},
                    "formation": entry["formation"],
                    "startXI": [
                        {"player": {"id": p["id"], "name": p["name"], "number": p["number"],
                                    "pos": p["position"], "grid": entry["grids"][p["id"]]}}
                        for p in entry["starters"]
                    ],
                    "substitutes": [
                        {"player": {"id": p["id"], "name": p["name"], "number": p["number"],
                                    "pos": p["position"], "grid": None}}
                        for p in entry["bench"]
                    ],
                }
            )
        dump(f"fixture_{fixture_id}_lineups.json", lineups)

        dump(
            f"fixture_{fixture_id}_statistics.json",
            [
                {"team": {"id": row["team_id"], "name": world.teams_by_id[row["team_id"]][1], "logo": None},
                 "statistics": row["stats"]}
                for row in world.match_team_stats[fixture_id]
            ],
        )

        players_payload = []
        by_team: dict[int, list] = {}
        for row in world.match_player_stats[fixture_id]:
            player = world.players[row["player_id"]]
            by_team.setdefault(row["team_id"], []).append(
                {"player": {"id": player["id"], "name": player["name"], "photo": None},
                 "statistics": [_player_stat_block(row)]}
            )
        for team_id, entries in by_team.items():
            players_payload.append(
                {"team": {"id": team_id, "name": world.teams_by_id[team_id][1], "logo": None},
                 "players": entries}
            )
        dump(f"fixture_{fixture_id}_players.json", players_payload)

    # Season player statistics (from finished matches only).
    totals = world.season_player_stats()
    players_response = []
    season_stat_by_player: dict[int, dict] = {}
    for player in world.players.values():
        b = totals.get(player["id"])
        if not b:
            continue
        rating = round(b["rating_sum"] / b["rating_count"], 2) if b["rating_count"] else None
        stat_block = {
            "team": {"id": player["team_id"], "name": world.teams_by_id[player["team_id"]][1], "logo": None},
            "league": {"id": LEAGUE_ID, "name": LEAGUE_NAME, "season": SEASON, "logo": None, "flag": None},
            "games": {
                "appearences": b["appearances"],
                "lineups": b["lineups"],
                "minutes": b["minutes"],
                "number": player["number"],
                "position": player["position"],
                "rating": f"{rating:.1f}" if rating is not None else None,
                "captain": False,
            },
            "substitutes": {"in": b["appearances"] - b["lineups"], "out": 0},
            "shots": {"total": b["shots_total"], "on": b["shots_on"]},
            "goals": {"total": b["goals"], "conceded": b["conceded"] if player["position"] == "G" else 0,
                      "assists": b["assists"], "saves": b["saves"] if player["position"] == "G" else None},
            "passes": {"total": b["passes_total"], "key": b["passes_key"],
                       "accuracy": f"{int(100 * b['passes_accurate'] / max(1, b['passes_attempted']))}%"
                       if b["passes_attempted"] else None},
            "tackles": {"total": b["tackles_total"], "blocks": b["tackles_blocks"],
                        "interceptions": b["tackles_interceptions"]},
            "duels": {"total": b["duels_total"], "won": b["duels_won"]},
            "dribbles": {"success": b["dribbles_success"], "attempts": b["dribbles_attempts"], "past": None},
            "fouls": {"drawn": b["fouls_drawn"], "committed": b["fouls_committed"]},
            "cards": {"yellow": b["cards_yellow"], "yellowred": b["cards_yellowred"], "red": b["cards_red"]},
            "penalty": {"won": 0, "commited": 0, "scored": 0, "missed": 0, "saved": 0},
        }
        players_response.append({"player": _player_block(player), "statistics": [stat_block]})
        season_stat_by_player[player["id"]] = stat_block
    dump("players.json", players_response)

    # Standings.
    standings_rows = []
    for row in world.standings_rows():
        team = world.teams_by_id[row["team_id"]]
        description = "Relegation" if row["rank"] >= len(TEAMS) - 1 else None
        standings_rows.append(
            {
                "rank": row["rank"],
                "team": {"id": row["team_id"], "name": team[1], "logo": None},
                "all": {"played": row["played"], "win": row["wins"], "draw": row["draws"],
                        "lose": row["losses"], "goals": {"for": row["goals_for"], "against": row["goals_against"]}},
                "home": {"played": row["home"]["played"], "win": row["home"]["wins"],
                         "draw": row["home"]["draws"], "lose": row["home"]["losses"],
                         "goals": {"for": row["home"]["gf"], "against": row["home"]["ga"]}},
                "away": {"played": row["away"]["played"], "win": row["away"]["wins"],
                         "draw": row["away"]["draws"], "lose": row["away"]["losses"],
                         "goals": {"for": row["away"]["gf"], "against": row["away"]["ga"]}},
                "goals_diff": row["goals_diff"],
                "points": row["points"],
                "form": row["form"] or None,
                "description": description,
                "status": None,
                "group": None,
                "update": datetime.combine(world.reference_date, time(4, 0), tzinfo=UTC).isoformat(),
            }
        )
    dump(
        "standings.json",
        [
            {
                "league": {"id": LEAGUE_ID, "name": LEAGUE_NAME, "country": COUNTRY,
                           "logo": None, "flag": None, "season": SEASON,
                           "standings": [standings_rows]},
            }
        ],
    )

    # Top scorers / assists.
    def top_players(key: str) -> list:
        def total(stat_block):
            value = stat_block["goals"][key]
            return value or 0

        ranked = sorted(
            (item for item in players_response if total(item["statistics"][0]) > 0),
            key=lambda item: total(item["statistics"][0]),
            reverse=True,
        )[:20]
        return ranked

    dump("topscorers.json", top_players("total"))
    dump("topassists.json", top_players("assists"))

    # Injuries (fixture-independent, league-season scope).
    rng = random.Random(SEED + 7)
    injuries = []
    pool = [p for p in world.players.values() if p["position"] != "G"]
    for chosen in rng.sample(pool, 6):
        injuries.append(
            {
                "fixture": {"id": None},
                "league": {"id": LEAGUE_ID, "name": LEAGUE_NAME, "season": SEASON, "logo": None, "flag": None},
                "player": {"id": chosen["id"], "name": chosen["name"], "photo": None, "type": "Missing" if rng.random() < 0.7 else "Doubtful"},
                "team": {"id": chosen["team_id"], "name": world.teams_by_id[chosen["team_id"]][1], "logo": None},
            }
        )
    dump("injuries.json", injuries)

    # Provider-shaped predictions for upcoming fixtures in the next two rounds.
    upcoming = [
        f
        for f in world.fixtures
        if f["status"] == "NS" and f["date"].date() <= world.reference_date + timedelta(days=14)
    ]
    standings = world.standings_rows()
    attack_rate = {
        row["team_id"]: (row["goals_for"] / row["played"]) if row["played"] else 1.3
        for row in standings
    }
    defense_rate = {
        row["team_id"]: (row["goals_against"] / row["played"]) if row["played"] else 1.2
        for row in standings
    }
    for f in upcoming:
        eh = clamp(1.4 * attack_rate[f["home"]] / max(0.5, defense_rate[f["away"]]) * 0.5
                   + 1.4 * attack_rate[f["home"]] * 0.5, 0.4, 3.4)
        ea = clamp(1.1 * attack_rate[f["away"]] / max(0.5, defense_rate[f["home"]]) * 0.5
                   + 1.1 * attack_rate[f["away"]] * 0.5, 0.3, 3.2)
        probs, best = _poisson_matrix(eh, ea)
        prediction = _prediction_block(world, f, probs, best, eh, ea)
        dump(f"predictions_fixture_{f['fixture_id']}.json", [prediction])

    meta = {
        "seed": SEED,
        "reference_date": reference_date.isoformat(),
        "league": {"id": LEAGUE_ID, "name": LEAGUE_NAME, "season": SEASON},
        "fixtures": len(fixtures_response),
        "detailed_fixtures": len(detailed),
        "players": len(players_response),
    }
    dump("meta.json", meta)
    print(json.dumps(meta, indent=2))


FORMATION_SHAPE = {"4-3-3": (4, 3), "4-2-3-1": (4, 1), "3-5-2": (3, 2), "4-4-2": (4, 2)}


def _player_block(player: dict) -> dict:
    return {
        "id": player["id"],
        "name": player["name"],
        "firstname": player["firstname"],
        "lastname": player["lastname"],
        "age": player["age"],
        "birth": player["birth"],
        "nationality": player["nationality"],
        "height": player["height"],
        "weight": player["weight"],
        "photo": None,
    }


def _player_stat_block(row: dict) -> dict:
    accuracy = f"{row['passes_accuracy']}%" if row.get("passes_accuracy") is not None else None
    return {
        "games": {
            "minutes": row["minutes"],
            "number": None,
            "position": row["position"],
            "rating": f"{row['rating']:.1f}" if row["rating"] is not None else None,
            "captain": row["is_captain"],
            "substitute": row["is_substitute"],
        },
        "substitutes": {"in": 1 if row["is_substitute"] else 0, "out": 0},
        "shots": {"total": row["shots_total"], "on": row["shots_on"]},
        "goals": {"total": row["goals"], "conceded": row["conceded"], "assists": row["assists"], "saves": row["saves"]},
        "passes": {"total": row["passes_total"], "key": row["passes_key"], "accuracy": accuracy},
        "tackles": {"total": row["tackles_total"], "blocks": row["tackles_blocks"], "interceptions": row["tackles_interceptions"]},
        "duels": {"total": row["duels_total"], "won": row["duels_won"]},
        "dribbles": {"success": row["dribbles_success"], "attempts": row["dribbles_attempts"], "past": None},
        "fouls": {"drawn": row["fouls_drawn"], "committed": row["fouls_committed"]},
        "cards": {"yellow": row["cards_yellow"], "yellowred": row["cards_yellowred"], "red": row["cards_red"]},
        "penalty": {"won": row["penalty_won"], "commited": row["penalty_committed"], "scored": row["penalty_scored"],
                    "missed": row["penalty_missed"], "saved": row["penalty_saved"]},
    }


def _poisson_matrix(expected_home: float, expected_away: float, max_goals: int = 8) -> tuple[dict[str, float], tuple[int, int]]:
    home_probs = [math.exp(-expected_home) * expected_home**i / math.factorial(i) for i in range(max_goals + 1)]
    away_probs = [math.exp(-expected_away) * expected_away**i / math.factorial(i) for i in range(max_goals + 1)]
    home = draw = away = 0.0
    best_score, best_p = (0, 0), -1.0
    for i, hp in enumerate(home_probs):
        for j, ap in enumerate(away_probs):
            p = hp * ap
            if p > best_p:
                best_p, best_score = p, (i, j)
            if i > j:
                home += p
            elif i == j:
                draw += p
            else:
                away += p
    total = home + draw + away
    return {"home": home / total, "draw": draw / total, "away": away / total}, best_score


def _prediction_block(world: DemoWorld, fixture: dict, probs: dict, best: tuple[int, int], eh: float, ea: float) -> dict:
    home, away = world.teams_by_id[fixture["home"]], world.teams_by_id[fixture["away"]]
    home_rows = next(r for r in world.standings_rows() if r["team_id"] == fixture["home"])
    away_rows = next(r for r in world.standings_rows() if r["team_id"] == fixture["away"])
    home_pct = round(probs["home"] * 100)
    draw_pct = round(probs["draw"] * 100)
    away_pct = 100 - home_pct - draw_pct
    if home_pct > away_pct:
        winner, advice = fixture["home"], f"Win or draw: {home[1]}"
    else:
        winner, advice = fixture["away"], f"Win or draw: {away[1]}"
    att_home = clamp(50 + (home[6] - away[6]), 5, 95)
    return {
        "teams": {
            "home": {
                "id": fixture["home"], "name": home[1], "logo": None,
                "last_5_matches": {
                    "form": home_rows["form"] or "",
                    "att": f"{int(clamp(home_rows['goals_for'] / max(1, home_rows['played']) * 40, 5, 95))}%",
                    "def": f"{int(clamp(100 - home_rows['goals_against'] / max(1, home_rows['played']) * 40, 5, 95))}%",
                    "goals": {
                        "for": {"total": home_rows["goals_for"], "average": f"{home_rows['goals_for'] / max(1, home_rows['played']):.1f}"},
                        "against": {"total": home_rows["goals_against"], "average": f"{home_rows['goals_against'] / max(1, home_rows['played']):.1f}"},
                    },
                },
            },
            "away": {
                "id": fixture["away"], "name": away[1], "logo": None,
                "last_5_matches": {
                    "form": away_rows["form"] or "",
                    "att": f"{int(clamp(away_rows['goals_for'] / max(1, away_rows['played']) * 40, 5, 95))}%",
                    "def": f"{int(clamp(100 - away_rows['goals_against'] / max(1, away_rows['played']) * 40, 5, 95))}%",
                    "goals": {
                        "for": {"total": away_rows["goals_for"], "average": f"{away_rows['goals_for'] / max(1, away_rows['played']):.1f}"},
                        "against": {"total": away_rows["goals_against"], "average": f"{away_rows['goals_against'] / max(1, away_rows['played']):.1f}"},
                    },
                },
            },
        },
        "comparison": {
            "total": {"home": f"{home_pct}%", "away": f"{away_pct}%"},
            "form": {"home": f"{home_pct}%", "away": f"{away_pct}%"},
            "att": {"home": f"{int(att_home)}%", "away": f"{100 - int(att_home)}%"},
            "def": {"home": f"{100 - int(att_home)}%", "away": f"{int(att_home)}%"},
            "poisson_distribution": {"home": f"{home_pct}%", "away": f"{away_pct}%"},
            "h2h": {"home": "50%", "away": "50%"},
            "goals": {"home": f"{home_pct}%", "away": f"{away_pct}%"},
            "raw": {"home": round(eh, 2), "away": round(ea, 2)},
        },
        "predictions": {
            "winner": {"id": winner, "name": world.teams_by_id[winner][1], "comment": "Win or draw"},
            "win_or_draw": True,
            "advice": advice,
            "percent": {"home": f"{home_pct}%", "draw": f"{draw_pct}%", "away": f"{away_pct}%"},
        },
        "expected_goals": {"home": round(eh, 2), "away": round(ea, 2)},
        "most_likely_score": {"home": best[0], "away": best[1]},
        "h2h": [],
    }


if __name__ == "__main__":
    main()
