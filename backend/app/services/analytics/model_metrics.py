"""Model track record (model-metrics-v1): accuracy, log-loss, Brier over backfilled predictions.

Scoring rules:
- Only predictions with a backfilled `actual_result` count, and only those whose
  `generated_at` precedes the fixture kickoff (leakage guard: a prediction made
  after kickoff would be built from statistics that already include the match).
- The naive `baseline-frequency-v1` model is scored over the same fixtures for
  reference: outcome frequencies of the league's finished fixtures strictly
  before each kickoff, Laplace-smoothed.
- Rows upsert on (model_version, league_id, season, metric) so re-runs are
  idempotent. With nothing scoreable the payload is empty (never zeros).
"""

from __future__ import annotations

import math
from bisect import bisect_left
from datetime import date, datetime

from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.db.models import Fixture, ModelMetric, Prediction
from app.services.analytics.config import (
    BASELINE_MODEL_VERSION,
    BASELINE_SMOOTHING_ALPHA,
    LOG_LOSS_CLIP,
    MODEL_METRICS_VERSION,
)

OUTCOMES = ("home", "draw", "away")
OUTCOME_INDEX = {"home": 0, "draw": 1, "away": 2}


def _naive_utc(value: datetime | None) -> datetime | None:
    """Normalize aware/naive datetimes (sqlite stores naive) for safe comparison."""
    return value.replace(tzinfo=None) if value is not None else None


# ── pure metric math (hand-testable) ─────────────────────────────────────────


def accuracy(probs: list[tuple[float, float, float]], outcomes: list[str]) -> float:
    if not probs:
        raise ValueError("no scored predictions")
    correct = 0
    for (h, d, a), outcome in zip(probs, outcomes, strict=True):
        argmax = max(range(3), key=lambda k: (h, d, a)[k])
        if OUTCOMES[argmax] == outcome:
            correct += 1
    return correct / len(probs)


def log_loss(probs: list[tuple[float, float, float]], outcomes: list[str]) -> float:
    if not probs:
        raise ValueError("no scored predictions")
    total = 0.0
    for (h, d, a), outcome in zip(probs, outcomes, strict=True):
        p = max((h, d, a)[OUTCOME_INDEX[outcome]], LOG_LOSS_CLIP)
        total += -math.log(p)
    return total / len(probs)


def brier(probs: list[tuple[float, float, float]], outcomes: list[str]) -> float:
    """Multiclass Brier score: mean of the sum of squared errors over the 3 outcomes."""
    if not probs:
        raise ValueError("no scored predictions")
    total = 0.0
    for (h, d, a), outcome in zip(probs, outcomes, strict=True):
        one_hot = [1.0 if o == outcome else 0.0 for o in OUTCOMES]
        total += sum((p - o) ** 2 for p, o in zip((h, d, a), one_hot, strict=True))
    return total / len(probs)


def baseline_frequencies(prior_counts: tuple[int, int, int]) -> tuple[float, float, float]:
    """Laplace-smoothed outcome frequencies from finished-match counts (home, draw, away)."""
    alpha = BASELINE_SMOOTHING_ALPHA
    total = sum(prior_counts) + 3 * alpha
    return tuple((c + alpha) / total for c in prior_counts)  # type: ignore[return-value]


# ───────────────────────────────────────────────────────────────── the service


class ModelMetricsService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def compute_league_metrics(
        self, league_id: int, season: int, model_version: str = "poisson-v1"
    ) -> dict:
        """Score `model_version` over its backfilled pre-kickoff predictions and the
        naive baseline over the same fixture set, persist both, and return the report."""
        scored = self._scored_predictions(league_id, season, model_version)
        model_summary = self._score(scored, league_id, season, model_version)

        fixtures = [entry["fixture"] for entry in scored]
        baseline_summary = self.compute_baseline_for_predictions(league_id, season, fixtures)

        return {
            "version": MODEL_METRICS_VERSION,
            "league_id": league_id,
            "season": season,
            "models": {
                model_version: model_summary,
                BASELINE_MODEL_VERSION: baseline_summary,
            },
            "total": model_summary["sample_size"],
            "note": None if model_summary["sample_size"] else "No scored predictions yet.",
        }

    # ------------------------------------------------------------ internals

    def _scored_predictions(
        self, league_id: int, season: int, model_version: str
    ) -> list[dict]:
        """Backfilled predictions generated before kickoff, with their fixtures."""
        rows = (
            self.db.query(Prediction, Fixture)
            .join(Fixture, Prediction.fixture_id == Fixture.id)
            .filter(
                Prediction.model_version == model_version,
                Prediction.actual_result.isnot(None),
                Fixture.league_id == league_id,
                Fixture.season == season,
            )
            .all()
        )
        scored: list[dict] = []
        for prediction, fixture in rows:
            generated = _naive_utc(prediction.generated_at)
            kickoff = _naive_utc(fixture.date_utc)
            # leakage guard: predictions created at/after kickoff are excluded
            if generated is None or kickoff is None or generated >= kickoff:
                continue
            scored.append(
                {
                    "fixture": fixture,
                    "probs": (
                        float(prediction.home_probability or 0.0),
                        float(prediction.draw_probability or 0.0),
                        float(prediction.away_probability or 0.0),
                    ),
                    "outcome": prediction.actual_result or "",
                }
            )
        return scored

    def _score(self, scored: list[dict], league_id: int, season: int, model_version: str) -> dict:
        if not scored:
            return {
                "model_version": model_version,
                "accuracy": None,
                "log_loss": None,
                "brier": None,
                "sample_size": 0,
                "window": None,
            }

        probs = [entry["probs"] for entry in scored]
        outcomes = [entry["outcome"] for entry in scored]
        metrics = {
            "accuracy": accuracy(probs, outcomes),
            "log_loss": log_loss(probs, outcomes),
            "brier": brier(probs, outcomes),
        }
        dates = [entry["fixture"].date_utc for entry in scored if entry["fixture"].date_utc]
        window = (
            {"start": min(dates).date().isoformat(), "end": max(dates).date().isoformat()}
            if dates
            else None
        )
        summary = {
            "model_version": model_version,
            **metrics,
            "sample_size": len(scored),
            "window": window,
        }
        self._persist(league_id, season, model_version, metrics, len(scored), window)
        return summary

    def _persist(
        self,
        league_id: int,
        season: int,
        model_version: str,
        metrics: dict[str, float],
        sample_size: int,
        window: dict | None,
    ) -> None:
        window_start = date.fromisoformat(window["start"]) if window else None
        window_end = date.fromisoformat(window["end"]) if window else None
        existing = {
            row.metric: row
            for row in self.db.query(ModelMetric).filter(
                ModelMetric.model_version == model_version,
                ModelMetric.league_id == league_id,
                ModelMetric.season == season,
            )
        }
        for metric_name, value in metrics.items():
            row = existing.get(metric_name)
            if row is None:
                row = ModelMetric(
                    model_version=model_version,
                    league_id=league_id,
                    season=season,
                    metric=metric_name,
                )
                self.db.add(row)
            row.value = value
            row.sample_size = sample_size
            row.feature_version = MODEL_METRICS_VERSION
            row.window_start = window_start
            row.window_end = window_end
            row.computed_at = utcnow()
        self.db.commit()

    # ------------------------------------------------------------- baseline

    def baseline_probabilities(self, fixture: Fixture) -> tuple[float, float, float] | None:
        """League outcome frequencies from finished fixtures strictly before kickoff."""
        if fixture.date_utc is None:
            return None
        prior = (
            self.db.query(Fixture)
            .filter(
                Fixture.league_id == fixture.league_id,
                Fixture.season == fixture.season,
                Fixture.status_short.in_(("FT", "AET", "PEN")),
                Fixture.home_goals.isnot(None),
                Fixture.away_goals.isnot(None),
                Fixture.date_utc < fixture.date_utc,
            )
            .all()
        )
        counts = [0, 0, 0]
        for prior_fixture in prior:
            if prior_fixture.home_goals > prior_fixture.away_goals:
                counts[0] += 1
            elif prior_fixture.away_goals > prior_fixture.home_goals:
                counts[2] += 1
            else:
                counts[1] += 1
        return baseline_frequencies(tuple(counts))  # type: ignore[arg-type]

    def compute_baseline_for_predictions(
        self, league_id: int, season: int, fixtures: list[Fixture]
    ) -> dict:
        """Score baseline-frequency-v1 over the same prediction-covered fixtures."""
        prior_rows = (
            self.db.query(Fixture.date_utc, Fixture.home_goals, Fixture.away_goals)
            .filter(
                Fixture.league_id == league_id,
                Fixture.season == season,
                Fixture.status_short.in_(("FT", "AET", "PEN")),
                Fixture.home_goals.isnot(None),
                Fixture.away_goals.isnot(None),
                Fixture.date_utc.isnot(None),
            )
            .order_by(Fixture.date_utc.asc())
            .all()
        )
        # Prefix counts over finished matches sorted by kickoff so each fixture
        # looks up strictly-prior counts in O(log N) instead of a per-fixture query.
        prior_dates: list[datetime] = []
        prefix_counts: list[tuple[int, int, int]] = [(0, 0, 0)]
        h_total = d_total = a_total = 0
        for dt, hg, ag in prior_rows:
            naive_dt = _naive_utc(dt)
            if naive_dt is None:
                continue
            if hg > ag:
                h_total += 1
            elif ag > hg:
                a_total += 1
            else:
                d_total += 1
            prior_dates.append(naive_dt)
            prefix_counts.append((h_total, d_total, a_total))

        probs: list[tuple[float, float, float]] = []
        outcomes: list[str] = []
        scored: list[dict] = []
        for fixture in fixtures:
            kickoff = _naive_utc(fixture.date_utc)
            if kickoff is None:
                continue
            idx = bisect_left(prior_dates, kickoff)
            probs.append(baseline_frequencies(prefix_counts[idx]))
            outcomes.append(fixture_home_or_away(fixture))
            scored.append({"fixture": fixture})
        if not scored:
            return {
                "model_version": BASELINE_MODEL_VERSION,
                "accuracy": None,
                "log_loss": None,
                "brier": None,
                "sample_size": 0,
                "window": None,
            }
        metrics = {
            "accuracy": accuracy(probs, outcomes),
            "log_loss": log_loss(probs, outcomes),
            "brier": brier(probs, outcomes),
        }
        dates = [entry["fixture"].date_utc for entry in scored if entry["fixture"].date_utc]
        window = (
            {"start": min(dates).date().isoformat(), "end": max(dates).date().isoformat()}
            if dates
            else None
        )
        summary = {
            "model_version": BASELINE_MODEL_VERSION,
            **metrics,
            "sample_size": len(scored),
            "window": window,
        }
        self._persist(league_id, season, BASELINE_MODEL_VERSION, metrics, len(scored), window)
        return summary


def fixture_home_or_away(fixture: Fixture) -> str:
    if fixture.home_goals > fixture.away_goals:
        return "home"
    if fixture.away_goals > fixture.home_goals:
        return "away"
    return "draw"
