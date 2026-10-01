# Analytics & prediction engine design (implemented Phase 4–5)

This document is the analytics engine design (spec §22.5). **Status: implemented** — `backend/app/services/analytics/` ships the form, insight, rating, strength, comparison, prediction and track-record services described below, behind versioned config in `analytics/config.py`. Current version strings:

| Version | Scope |
|---|---|
| `player-score-v1` | Composite player rating (7 components, position profiles, shrinkage) |
| `team-score-v2` | Team strength (v2: consistency counts same-league-season fixtures only) |
| `comparison-thresholds-v1` | Rule-table comparison verdicts |
| `insight-rules-v1` / `trending-v1` | System insights / dashboard trending |
| `form-windows-v1` | Rolling form windows |
| `poisson-v1` | Goal model: overall rates, shrinkage, pure Poisson matrix (default served model) |
| `poisson-v1.1` | Goal model: venue-split attack/defense rates + Dixon-Coles low-score correction (`DC_RHO`); optional, not default |
| `prediction-features-v2` | Feature-snapshot version stored on `prediction_runs` (inputs include the split rates) |
| `baseline-frequency-v1` | Naive reference model for the track record |
| `model-metrics-v1` | Track-record scoring definitions (below) |

The V2 columns of the catalog remain unimplemented (schema-ready).

## 1. Service catalog (spec §6)

| Service | Phase | Responsibility |
|---|---|---|
| `PlayerRatingService` | 4 | Explainable composite player score |
| `PlayerFormService` | 4 | Rolling form (last 3/5/10 + season avg + trend direction) from `fixture_player_statistics` |
| `PlayerComparisonService` | 4 | Metric deltas + verdict via rule table |
| `TeamStrengthService` | 4 | Attack/defense/consistency components from `team_season_statistics` + fixtures |
| `TeamFormService` | 4 | Rolling PPG/form deltas, home/away splits |
| `TeamComparisonService` | 4 | Team comparison + H2H narrative |
| `PredictionService` | 5 | Poisson goal model (V1); `PredictionModel` interface for V2 swap-in |
| Momentum / Similarity / Simulation / Backtest / Report | V2 | Slots reserved in schema & config |

Rules enforced by design:
- **Services only** — no scoring math inline in routes or React components; routes call services, services call repositories.
- **Explainability** — every score returns `{overall, components{...}, weights_version}` (shape per spec §6). Components are the seven canonical keys for players (attack, chance_creation, finishing, progression, defense, consistency, recent_form) and equivalents for teams.
- **Central, versioned weights** — one config module (`app/analysis/weights.py`) holds named weight sets (`player-score-v1`, `team-score-v1`, `match-momentum-v1`, position profiles `GK/CB/FB/DM/CM/AM/WG/ST`); changing weights creates a new version, never edits history.

## 2. Comparison verdicts (V1, deterministic)

A **rule table** (data, not scattered strings) drives narratives:

```python
@dataclass(frozen=True)
class ComparisonRule:
    metric: str            # dotted path into the comparison payload
    label: str             # human name, e.g. "scoring output"
    higher_is_better: bool
    threshold: float       # minimum delta to trigger a claim
    template: str          # "{winner} has superior scoring output."
```

The evaluator compares both subjects per rule, emits ordered claims only when `|delta| >= threshold`, plus a final overall verdict. Thresholds live in config (`comparison-thresholds-v1`), never inline. No LLM involved.

## 3. Poisson goal model (V1, spec §2.4)

**Features (all from our own DB — never the provider's prediction endpoint):** per-team recent scoring/conceding rates (league-normalized), home/attack and away/defense splits, league average goals, home advantage factor; small-sample shrinkage toward league mean (early season / promoted teams get lower confidence, stated in output).

**Math:** λ_home = league_home_avg × home_attack_strength × away_defense_weakness; λ_away symmetric; Dixon-Coles low-score adjustment optional in V2; score matrix P(i,j) = Poisson(i; λ_home)·Poisson(j; λ_away) for 0..10 → derives home/draw/away probabilities, most-likely scoreline, over/under 2.5, BTTS.

**Storage (spec §13):** every run writes `predictions` with `model_version="poisson-v1"`, `generated_at`, inputs snapshot hash; `actual_result` backfilled by a worker when the fixture finishes. Runs audited in `prediction_runs`.

**External signal:** API-Football's `/predictions` output is displayed as a separate, clearly-labelled "External signal" card — never merged into our probabilities without an explicit annotation.

**Swappability:** `PredictionModel` ABC (`fit/predict_proba/predict_scoreline/version`) in `app/analysis/models/`; Poisson is the first implementation. V2 adds Elo, logistic regression, LightGBM behind the same interface; ensemble weights chosen by validation performance (backtesting), not guessed.

## 4. System insights (V1)

Fixed rule set over form/aggregate tables (spec §9): win-streaks, rolling-rating vs season average deltas, consecutive-conceded streaks, home/away PPG gaps. Implemented as data-driven rules with thresholds in config; V2 generalizes into typed insight objects (`type/severity/title/description/evidence[]`) + anomaly detection (rolling z-score/IQR).

## 5. Responsible presentation (binding for Phases 3–5 UI)

Every prediction surface carries the fixed banner: *"Predictions are probabilistic estimates based on historical and current data. They are not guaranteed outcomes."* Rule-based outputs are never labelled "AI". Derived metrics (momentum etc.) are always labelled as derived, never attributed to the provider.

## 6. Model track record (model-metrics-v1)

Every stored prediction carries `actual_result` (backfilled by the worker when the fixture finishes).
`ModelMetricsService.compute_league_metrics(league_id, season)` scores them:

- **Leakage guard**: only predictions whose `generated_at` precedes the fixture kickoff are scored;
  later-generated predictions are excluded (and counted). On-demand generation is likewise restricted
  to not-started fixtures (`serve_fixture` refuses finished ones), so a prediction can never be built
  from statistics that include its own match.
- **Metrics**: accuracy (argmax of the stored 1X2 probabilities), multiclass log-loss (clipped at
  `LOG_LOSS_CLIP = 1e-7`) and the multiclass Brier score (sum of squared errors over the three
  outcomes, averaged over fixtures).
- **Baseline** (`baseline-frequency-v1`): for each scored fixture, the league's historical
  home/draw/away frequencies computed only from finished fixtures strictly before that kickoff,
  Laplace-smoothed (`BASELINE_SMOOTHING_ALPHA = 1.0`). It is scored over exactly the same fixture set.
- **Storage**: one `model_metrics` row per `(model_version, league_id, season, metric)` (upsert —
  idempotent), with sample size and the scored window. The job runs daily in the worker
  (`compute_model_metrics`) and ad hoc via `python -m scripts.sync metrics --league … --season …`.
- **Presentation**: `GET /leagues/{id}/model-metrics` and the league page "Track record" tab show
  model vs baseline with sample size; below `METRICS_LOW_SAMPLE_THRESHOLD = 30` scored predictions the
  surface states the sample is indicative only. With zero scored predictions it shows an empty state,
  never zeros.
