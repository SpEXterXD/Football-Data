"""PredictionService (Phase 5): Poisson goal model over our own data.

Features come exclusively from stored fixtures (never the provider's
prediction endpoint); every generation writes an audited `predictions` row
(unique per fixture+model_version) and a `prediction_runs` audit record.
Finished fixtures backfill `actual_result` so V2 backtesting has ground truth.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.db.base import utcnow
from app.db.models import Fixture, Prediction, PredictionRun, ProviderPrediction, Team, TeamSeasonStatistic
from app.services.analytics.config import (
    PREDICTION_BANNER,
    PREDICTION_FEATURES_VERSION,
    PROVIDER_PREDICTION_LABEL,
)
from app.services.analytics.models import ModelFeatures, PredictionModel, make_prediction_model
from app.services.analytics.models.poisson import derive_markets

FINISHED_STATUSES = ("FT", "AET", "PEN")


class PredictionNotPossible(Exception):
    """Raised when the stored data cannot support a prediction yet."""


class PredictionService:
    def __init__(self, db: Session, model: PredictionModel | None = None) -> None:
        self.db = db
        self.model = model or make_prediction_model()

    # ------------------------------------------------------------- features

    def _league_goal_averages(self, league_id: int, season: int) -> tuple[float, float, int]:
        count, home_goals, away_goals = (
            self.db.query(
                func.count(Fixture.id),
                func.sum(Fixture.home_goals),
                func.sum(Fixture.away_goals),
            )
            .filter(
                Fixture.league_id == league_id,
                Fixture.season == season,
                Fixture.status_short.in_(FINISHED_STATUSES),
                Fixture.home_goals.isnot(None),
                Fixture.away_goals.isnot(None),
            )
            .one()
        )
        if not count:
            raise PredictionNotPossible(
                "No finished matches in this league-season yet; the model has no baseline."
            )
        return (
            round(float(home_goals or 0) / count, 3),
            round(float(away_goals or 0) / count, 3),
            int(count),
        )

    def _team_rates_from_row(self, row: TeamSeasonStatistic | None) -> tuple[float, float, int]:
        """(attack ratio, defense ratio, matches) vs the per-team league average."""
        if row is None or not row.played:
            return 1.0, 1.0, 0
        return float(row.goals_for or 0) / row.played, float(row.goals_against or 0) / row.played, row.played

    def _team_split_rates_from_row(
        self, row: TeamSeasonStatistic | None, venue: str
    ) -> tuple[float | None, float | None, int]:
        """(attack rate, defense rate, matches) for the team's home or away split.

        None rates mean the split has no sample; the model falls back to overall.
        """
        if row is None:
            return None, None, 0
        if venue == "home":
            played, gf, ga = row.home_played, row.home_goals_for, row.home_goals_against
        else:
            played, gf, ga = row.away_played, row.away_goals_for, row.away_goals_against
        if not played:
            return None, None, 0
        return float(gf or 0) / played, float(ga or 0) / played, played

    def _team_season_row(self, team_id: int, league_id: int, season: int) -> TeamSeasonStatistic | None:
        return (
            self.db.query(TeamSeasonStatistic)
            .filter(
                TeamSeasonStatistic.team_id == team_id,
                TeamSeasonStatistic.league_id == league_id,
                TeamSeasonStatistic.season == season,
            )
            .one_or_none()
        )

    def _features(
        self,
        fixture: Fixture,
        league_avg: tuple[float, float, int] | None = None,
        team_rows: dict[int, TeamSeasonStatistic] | None = None,
    ) -> tuple[ModelFeatures, dict]:
        league_id, season = fixture.league_id, fixture.season
        if league_id is None or season is None:
            raise PredictionNotPossible("Fixture is missing league/season context.")
        home_id, away_id = fixture.home_team_id, fixture.away_team_id
        if home_id is None or away_id is None:
            raise PredictionNotPossible("Fixture teams are not known yet.")

        league_home_avg, league_away_avg, league_matches = (
            league_avg if league_avg is not None else self._league_goal_averages(league_id, season)
        )
        league_per_team = (league_home_avg + league_away_avg) / 2

        home_row = (
            team_rows.get(home_id)
            if team_rows is not None
            else self._team_season_row(home_id, league_id, season)
        )
        away_row = (
            team_rows.get(away_id)
            if team_rows is not None
            else self._team_season_row(away_id, league_id, season)
        )
        home_gf, home_ga, home_n = self._team_rates_from_row(home_row)
        away_gf, away_ga, away_n = self._team_rates_from_row(away_row)
        home_gf_h, home_ga_h, home_home_n = self._team_split_rates_from_row(home_row, "home")
        away_gf_a, away_ga_a, away_away_n = self._team_split_rates_from_row(away_row, "away")

        def ratio(rate: float) -> float:
            return round(rate / league_per_team, 3) if league_per_team > 0 else 1.0

        def ratio_opt(rate: float | None) -> float | None:
            return round(rate / league_per_team, 3) if rate is not None and league_per_team > 0 else None

        features = ModelFeatures(
            home_team_id=home_id,
            away_team_id=away_id,
            home_attack=ratio(home_gf),
            home_defense=ratio(home_ga),
            away_attack=ratio(away_gf),
            away_defense=ratio(away_ga),
            league_home_avg=league_home_avg,
            league_away_avg=league_away_avg,
            home_matches=home_n,
            away_matches=away_n,
            home_attack_home=ratio_opt(home_gf_h),
            home_defense_home=ratio_opt(home_ga_h),
            home_home_matches=home_home_n,
            away_attack_away=ratio_opt(away_gf_a),
            away_defense_away=ratio_opt(away_ga_a),
            away_away_matches=away_away_n,
        )
        def _team_inputs(gf: float, ga: float, matches: int) -> dict:
            return {
                "goals_for_per_game": round(gf, 3),
                "goals_against_per_game": round(ga, 3),
                "matches": matches,
            }

        def _split_inputs(gf: float | None, ga: float | None, matches: int) -> dict:
            return {
                "goals_for_per_game": round(gf, 3) if gf is not None else None,
                "goals_against_per_game": round(ga, 3) if ga is not None else None,
                "matches": matches,
            }

        inputs = {
            "league_home_avg": league_home_avg,
            "league_away_avg": league_away_avg,
            "league_matches": league_matches,
            "home_team": _team_inputs(home_gf, home_ga, home_n),
            "away_team": _team_inputs(away_gf, away_ga, away_n),
            "home_team_home_split": _split_inputs(home_gf_h, home_ga_h, home_home_n),
            "away_team_away_split": _split_inputs(away_gf_a, away_ga_a, away_away_n),
        }
        return features, inputs

    # --------------------------------------------------------- inputs + hash

    def _inputs_hash(self, inputs: dict) -> str:
        """Hash the model version + feature inputs (never the outputs), so a model
        change or any upstream data change forces regeneration."""
        payload = {"model_version": self.model.version, "inputs": inputs}
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]

    def _latest_hash_for_fixture(self, fixture_id: int) -> str | None:
        """Latest completed run's inputs hash for a single fixture, stopping at first hit."""
        runs = (
            self.db.query(PredictionRun.params)
            .filter(
                PredictionRun.model_version == self.model.version,
                PredictionRun.status == "completed",
            )
            .order_by(PredictionRun.id.desc())
        )
        for (params,) in runs:
            if not params:
                continue
            if params.get("fixture_id") == fixture_id and isinstance(params.get("inputs_hash"), str):
                return params["inputs_hash"]
        return None

    def _latest_hash_by_fixture(self) -> dict[int, str]:
        """Latest completed run's inputs hash per fixture for the current model.

        Runs store fixture_id/inputs_hash in their JSON params (no fixture column),
        so the mapping is rebuilt in Python; retention pruning keeps this bounded.
        """
        runs = (
            self.db.query(PredictionRun.params)
            .filter(
                PredictionRun.model_version == self.model.version,
                PredictionRun.status == "completed",
            )
            .order_by(PredictionRun.id.desc())
            .all()
        )
        latest: dict[int, str] = {}
        for (params,) in runs:
            if not params:
                continue
            fixture_id = params.get("fixture_id")
            inputs_hash = params.get("inputs_hash")
            if isinstance(fixture_id, int) and isinstance(inputs_hash, str):
                latest.setdefault(fixture_id, inputs_hash)
        return latest

    # ------------------------------------------------------------ generation

    def predict_fixture(self, fixture_id: int, run_type: str = "on_demand") -> dict:
        fixture = self._get_started_fixture(fixture_id)
        features, inputs = self._features(fixture)
        return self._generate(fixture, features, inputs, run_type=run_type)

    def _get_started_fixture(self, fixture_id: int) -> Fixture:
        fixture = self.db.get(Fixture, fixture_id)
        if fixture is None:
            raise LookupError(f"Fixture {fixture_id} not found")
        if fixture.status_short not in ("NS",):
            raise PredictionNotPossible(
                f"Predictions are generated for not-started fixtures only "
                f"(fixture {fixture_id} is {fixture.status_short})."
            )
        return fixture

    def _generate(self, fixture: Fixture, features: ModelFeatures, inputs: dict, run_type: str) -> dict:
        run = PredictionRun(
            model_version=self.model.version,
            feature_version=PREDICTION_FEATURES_VERSION,
            run_type=run_type,
            params={"fixture_id": fixture.id},
            status="running",
        )
        self.db.add(run)
        try:
            prediction = self.model.predict(features)
            row = self._upsert_prediction(fixture, prediction)
            run.params = {
                **run.params,
                "inputs": inputs,
                "inputs_hash": self._inputs_hash(inputs),
            }
            run.fixtures_count = 1
            run.status = "completed"
            run.finished_at = utcnow()
            self.db.commit()
        except Exception as exc:
            self.db.rollback()
            run.status = "failed"
            run.error = str(exc)
            run.finished_at = utcnow()
            self.db.add(run)
            self.db.commit()
            raise

        return self._payload(fixture, row, inputs)

    def refresh_league(self, league_id: int, season: int, limit: int | None = None) -> dict:
        """Generate predictions for not-started fixtures, skipping unchanged inputs.

        A fixture is skipped (no run row, no upsert) when the inputs hash (including
        the model version) matches the latest stored run's hash.
        """
        query = (
            self.db.query(Fixture)
            .filter(
                Fixture.league_id == league_id,
                Fixture.season == season,
                Fixture.status_short == "NS",
            )
            .order_by(Fixture.date_utc.asc())
        )
        if limit:
            query = query.limit(limit)
        fixtures = query.all()

        latest_hash = self._latest_hash_by_fixture()
        generated = skipped_unchanged = skipped_errors = 0
        errors: list[str] = []
        if not fixtures:
            return {
                "league_id": league_id,
                "season": season,
                "generated": 0,
                "skipped_unchanged": 0,
                "skipped_errors": 0,
                "errors": [],
            }

        try:
            league_avg = self._league_goal_averages(league_id, season)
        except PredictionNotPossible as exc:
            for fixture in fixtures:
                skipped_errors += 1
                errors.append(f"fixture {fixture.id}: {exc}")
            return {
                "league_id": league_id,
                "season": season,
                "generated": 0,
                "skipped_unchanged": 0,
                "skipped_errors": skipped_errors,
                "errors": errors,
            }

        team_rows = {
            row.team_id: row
            for row in self.db.query(TeamSeasonStatistic).filter(
                TeamSeasonStatistic.league_id == league_id,
                TeamSeasonStatistic.season == season,
            )
        }
        for fixture in fixtures:
            try:
                features, inputs = self._features(fixture, league_avg=league_avg, team_rows=team_rows)
            except PredictionNotPossible as exc:
                skipped_errors += 1
                errors.append(f"fixture {fixture.id}: {exc}")
                continue
            if latest_hash.get(fixture.id) == self._inputs_hash(inputs):
                skipped_unchanged += 1
                continue
            try:
                self._generate(fixture, features, inputs, run_type="scheduled")
                generated += 1
            except Exception as exc:  # noqa: BLE001 (one bad fixture must not stop the sweep)
                skipped_errors += 1
                errors.append(f"fixture {fixture.id}: {exc}")
        return {
            "league_id": league_id,
            "season": season,
            "generated": generated,
            "skipped_unchanged": skipped_unchanged,
            "skipped_errors": skipped_errors,
            "errors": errors,
        }

    def _upsert_prediction(self, fixture: Fixture, prediction) -> Prediction:
        row = (
            self.db.query(Prediction)
            .filter(Prediction.fixture_id == fixture.id, Prediction.model_version == self.model.version)
            .one_or_none()
        )
        if row is None:
            row = Prediction(fixture_id=fixture.id, model_version=self.model.version)
            self.db.add(row)
        row.home_probability = prediction.home_probability
        row.draw_probability = prediction.draw_probability
        row.away_probability = prediction.away_probability
        row.expected_home_goals = prediction.expected_home_goals
        row.expected_away_goals = prediction.expected_away_goals
        row.predicted_home_goals = prediction.predicted_home_goals
        row.predicted_away_goals = prediction.predicted_away_goals
        row.predicted_score = f"{prediction.predicted_home_goals}-{prediction.predicted_away_goals}"
        row.generated_at = utcnow()
        self.db.flush()
        return row

    # -------------------------------------------------------------- backfill

    def backfill_results(self) -> int:
        """Fill actual_result for finished fixtures that have a stored prediction."""
        rows = (
            self.db.query(Prediction, Fixture)
            .join(Fixture, Prediction.fixture_id == Fixture.id)
            .filter(
                Prediction.model_version == self.model.version,
                Prediction.actual_result.is_(None),
                Fixture.status_short.in_(FINISHED_STATUSES),
                Fixture.home_goals.isnot(None),
                Fixture.away_goals.isnot(None),
            )
            .all()
        )
        count = 0
        for prediction, fixture in rows:
            if fixture.home_goals > fixture.away_goals:
                outcome = "home"
            elif fixture.away_goals > fixture.home_goals:
                outcome = "away"
            else:
                outcome = "draw"
            prediction.actual_result = outcome
            prediction.actual_home_goals = fixture.home_goals
            prediction.actual_away_goals = fixture.away_goals
            count += 1
        if count:
            self.db.commit()
        return count

    # ------------------------------------------------------------------ read

    def get_stored(self, fixture_id: int) -> Prediction | None:
        return (
            self.db.query(Prediction)
            .filter(Prediction.fixture_id == fixture_id, Prediction.model_version == self.model.version)
            .one_or_none()
        )

    def serve_fixture(self, fixture_id: int) -> dict:
        """Stored prediction when the inputs hash is unchanged; regenerates otherwise.

        For not-started fixtures this makes repeat GETs idempotent and cheap
        (hash comparison only). Finished/live fixtures with a stored prediction
        are served as-is; without one they are refused because generating after
        kickoff would leak the match into its own prediction.
        """
        fixture = self.db.get(Fixture, fixture_id)
        if fixture is None:
            raise LookupError(f"Fixture {fixture_id} not found")
        row = self.get_stored(fixture_id)

        if fixture.status_short == "NS":
            try:
                features, inputs = self._features(fixture)
            except PredictionNotPossible:
                features = inputs = None
            if features is not None:
                if row is None or self._latest_hash_for_fixture(fixture_id) != self._inputs_hash(inputs):
                    return self._generate(fixture, features, inputs, run_type="on_demand")

        if row is None:
            raise PredictionNotPossible(
                f"No stored prediction for fixture {fixture_id} (status "
                f"{fixture.status_short}); predictions are generated for "
                "not-started fixtures only."
            )
        return self._payload(fixture, row, inputs={})

    def refresh_fixture(self, fixture_id: int) -> dict:
        """Forced regeneration (POST /prediction/refresh), bypassing the hash check."""
        fixture = self._get_started_fixture(fixture_id)
        features, inputs = self._features(fixture)
        return self._generate(fixture, features, inputs, run_type="on_demand")

    def league_model_pick(self, league_id: int, season: int) -> dict | None:
        """Highest-confidence stored prediction among upcoming fixtures.

        Selection (all here in the service layer): confidence tier first, then
        the strongest favorite, then the soonest kickoff. None when nothing is
        stored yet.
        """
        from app.api.v1.fixtures import serialize_fixture

        rows = (
            self.db.query(Fixture, Prediction)
            .options(joinedload(Fixture.home_team), joinedload(Fixture.away_team))
            .join(
                Prediction,
                (Prediction.fixture_id == Fixture.id)
                & (Prediction.model_version == self.model.version),
            )
            .filter(
                Fixture.league_id == league_id,
                Fixture.season == season,
                Fixture.status_short == "NS",
            )
            .all()
        )
        if not rows:
            return None

        played_by_team = {
            team_id: count or 0
            for team_id, count in self.db.query(
                TeamSeasonStatistic.team_id, TeamSeasonStatistic.played
            ).filter(
                TeamSeasonStatistic.league_id == league_id,
                TeamSeasonStatistic.season == season,
            )
        }
        tier = {"high": 0, "medium": 1, "low": 2}
        candidate = None
        for fixture, prediction in rows:
            probs = [prediction.home_probability, prediction.draw_probability, prediction.away_probability]
            if any(p is None for p in probs):
                continue
            strength = max(probs)
            if fixture.home_team_id is None or fixture.away_team_id is None:
                confidence = "low"
            else:
                confidence = (
                    self.model.confidence(
                        ModelFeatures(
                            home_team_id=fixture.home_team_id,
                            away_team_id=fixture.away_team_id,
                            home_matches=played_by_team.get(fixture.home_team_id, 0),
                            away_matches=played_by_team.get(fixture.away_team_id, 0),
                        )
                    )
                    or "low"
                )
            key = (tier.get(confidence, 3), -strength, fixture.date_utc or datetime.max)
            if candidate is None or key < candidate[0]:
                candidate = (key, fixture, prediction, confidence)
        if candidate is None:
            return None

        _key, fixture, prediction, confidence = candidate
        return {
            "fixture": serialize_fixture(fixture).model_dump(),
            "model_version": self.model.version,
            "probabilities": {
                "home": float(prediction.home_probability) if prediction.home_probability is not None else None,
                "draw": float(prediction.draw_probability) if prediction.draw_probability is not None else None,
                "away": float(prediction.away_probability) if prediction.away_probability is not None else None,
            },
            "predicted_score": prediction.predicted_score,
            "confidence": confidence,
            "banner": PREDICTION_BANNER,
        }

    def external_signal(self, fixture_id: int) -> dict | None:
        """Normalized provider prediction (the labelled "External signal" card).

        Read from `provider_predictions` (worker-synced); never merged with our
        probabilities and never fetched at request time.
        """
        row = (
            self.db.query(ProviderPrediction)
            .filter(ProviderPrediction.fixture_id == fixture_id)
            .one_or_none()
        )
        if row is None:
            return None
        payload = row.payload or {}
        predictions = payload.get("predictions") or {}

        def _pct(value):
            if isinstance(value, str) and value.strip().endswith("%"):
                try:
                    return float(value.strip().rstrip("%")) / 100.0
                except ValueError:
                    return None
            return value

        percent = predictions.get("percent") or payload.get("percent")
        probabilities = (
            {k: _pct(v) for k, v in percent.items()} if isinstance(percent, dict) and percent else None
        )
        return {
            "provider": "API-Football",
            "label": PROVIDER_PREDICTION_LABEL,
            "advice": predictions.get("advice"),
            "probabilities": probabilities,
            "expected_goals": payload.get("expected_goals") or predictions.get("expected_goals"),
            "most_likely_score": payload.get("most_likely_score") or predictions.get("most_likely_score"),
            "fetched_at": row.fetched_at.isoformat() if row.fetched_at else None,
            "raw": payload,
        }

    def _sample_confidence(self, fixture: Fixture) -> str | None:
        """Model confidence from how many matches each team has behind its rates.

        Uses the same thresholds as the model itself (model.confidence on a
        features shell) so there is a single definition of low/medium/high.
        """
        if fixture.league_id is None or fixture.season is None:
            return None
        if fixture.home_team_id is None or fixture.away_team_id is None:
            return None
        rows = (
            self.db.query(TeamSeasonStatistic.team_id, TeamSeasonStatistic.played)
            .filter(
                TeamSeasonStatistic.team_id.in_([fixture.home_team_id, fixture.away_team_id]),
                TeamSeasonStatistic.league_id == fixture.league_id,
                TeamSeasonStatistic.season == fixture.season,
            )
            .all()
        )
        played = {team_id: count or 0 for team_id, count in rows}
        features = ModelFeatures(
            home_team_id=fixture.home_team_id,
            away_team_id=fixture.away_team_id,
            home_matches=played.get(fixture.home_team_id, 0),
            away_matches=played.get(fixture.away_team_id, 0),
        )
        return self.model.confidence(features)

    def _payload(self, fixture: Fixture, row: Prediction, inputs: dict) -> dict:
        home = self.db.get(Team, fixture.home_team_id) if fixture.home_team_id else None
        away = self.db.get(Team, fixture.away_team_id) if fixture.away_team_id else None

        over_2_5 = btts = None
        if row.expected_home_goals is not None and row.expected_away_goals is not None:
            # Re-derive the matrix markets from the stored (Numeric-rounded) λ
            # values through the model's own derivation so payload and predict()
            # cannot drift. λ is normalized to storage precision first so freshly
            # generated and DB-backed payloads agree exactly; these can still sit
            # within ~1e-3 of a full-precision predict() call.
            markets = derive_markets(
                round(float(row.expected_home_goals), 3), round(float(row.expected_away_goals), 3)
            )
            over_2_5 = round(markets["over_2_5"], 4)
            btts = round(markets["btts"], 4)

        return {
            "model_version": self.model.version,
            "fixture_id": fixture.id,
            "home_team": {"id": home.id, "name": home.name} if home else None,
            "away_team": {"id": away.id, "name": away.name} if away else None,
            # Rounded to the storage precision so freshly generated and DB-backed
            # payloads are byte-identical (Numeric(5,4) / Numeric(6,3) columns).
            "probabilities": {
                "home": round(float(row.home_probability), 4) if row.home_probability is not None else None,
                "draw": round(float(row.draw_probability), 4) if row.draw_probability is not None else None,
                "away": round(float(row.away_probability), 4) if row.away_probability is not None else None,
            },
            "expected_goals": {
                "home": round(float(row.expected_home_goals), 3) if row.expected_home_goals is not None else None,
                "away": round(float(row.expected_away_goals), 3) if row.expected_away_goals is not None else None,
            },
            "predicted_score": row.predicted_score,
            "over_under_2_5": over_2_5,
            "btts": btts,
            "confidence": self._sample_confidence(fixture),
            "actual_result": row.actual_result,
            "inputs": inputs,
            "banner": PREDICTION_BANNER,
        }
