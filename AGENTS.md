# Football Intelligence — Project Context

> Hand this document (whole file) to any LLM/agent working in this repository. It describes what the
> project is, its invariants, how to run and test it, and the current backlog. Keep it updated when
> architecture-level facts change.

## 1. What this project is

A football (soccer) analytics platform built on the **API-Football v3** API: background ingestion into
PostgreSQL, a FastAPI read API, and a Next.js dashboard — plus an explainable analytics layer
(player ratings, team strength, comparisons, rule-based insights) and a Poisson match-prediction
engine with honest, responsible presentation.

Build-plan status (the "master plan" is referenced as `spec §N` but is **not** in the repo; the
authoritative in-repo docs are `docs/ARCHITECTURE.md`, `docs/DATABASE.md`, `docs/INGESTION.md`,
`docs/ANALYTICS.md`):

- ✅ **Phase 1 — Infrastructure**: Docker Compose (db, redis, backend, worker, frontend), Alembic, Celery worker+beat, config/logging.
- ✅ **Phase 2 — Data layer**: full §12 schema, API-Football client (rate limiting, Redis caching with per-endpoint TTLs, retries, batching), coverage-aware sync services, idempotent upserts, `sync_runs` audit, demo mode.
- ✅ **Phase 3 — Core UI**: dashboard, league, match center (timeline/stats/line-ups/prediction tabs), team, player pages; comparison pages; full search page.
- ✅ **Phase 4 — Analytics**: form services, explainable player rating, team strength, comparisons with rule-table verdicts + head-to-head, rule-based insights, dashboard trending.
- ✅ **Phase 5 — Prediction**: `PredictionModel` ABC + `PoissonGoalModel` (`poisson-v1`) and `PoissonSplitGoalModel` (`poisson-v1.1`, venue splits + Dixon-Coles), prediction storage + audit runs + inputs-hash skip + result backfill, provider "external signal" kept separate, responsible-language banner, worker tasks + CLI.
- ✅ **Track record (post-plan hardening)**: `ModelMetricsService` (`model-metrics-v1`) scores backfilled, pre-kickoff predictions (accuracy/log-loss/Brier) against a naive frequency baseline, surfaced on the league page; retention pruning bounds the audit tables.
- ❌ **Phase 6 — Hardening (not started)**: auth + favorites endpoints (schema exists), clean-clone Docker verification.
- ❌ **V2 (not started, schema-ready)**: Elo/LightGBM/ensemble models behind the same ABC, Monte Carlo simulation, scouting, reports, personalized dashboard.

Test suite: **98 backend tests** (zero API key, zero network — SQLite + static fake provider) and **11 frontend tests** (`npm test`, vitest + testing-library). Ruff-clean; frontend passes `tsc --noEmit` and `next build`. The repo is under **git** but has **no CI/CD** — run the local checks in section 4 manually and keep the suite green between commits.

## 2. Golden rules (invariants — never break these)

1. **The browser never talks to API-Football.** Only the Celery worker and explicit CLI syncs
   (`python -m scripts.sync …`) import the provider. Read endpoints serve exclusively from
   PostgreSQL/Redis. This is the quota-protection boundary.
2. **No scoring math outside `app/services/analytics/`.** Routes do parse → service → serialize.
   All weights/thresholds live in `app/services/analytics/config.py` behind version strings
   (`player-score-v1`, `team-score-v2`, `comparison-thresholds-v1`, `insight-rules-v1`,
   `trending-v1`, `form-windows-v1`, `poisson-v1`, `poisson-v1.1`, `baseline-frequency-v1`,
   `model-metrics-v1`, `prediction-features-v2`). Changing a number or an output's meaning = bump
   the version; never silently rewrite what historical outputs meant.
3. **Never fabricate football data.** Missing fields are stored as `NULL` and rendered as N/A in the
   UI — never zeros, never invented values. Analytics components with missing inputs are `None` and
   excluded from weighted means (weights renormalized).
4. **Every score is explainable**: payloads return `{overall, components: {name: {score, weight,
   inputs}}, weights_version, confidence, sample}`.
5. **External provider predictions are never merged with ours.** Raw API-Football `/predictions`
   payloads live in `provider_predictions` and render as a separate, labelled "External signal" card.
6. **Every prediction surface shows the fixed banner** (see `PREDICTION_BANNER` in
   `analytics/config.py`): "Predictions are probabilistic estimates … not guaranteed outcomes."
   Rule-based outputs are never labelled "AI".
7. **Ingestion is idempotent** (natural-key upserts) and every sync job is audited via `track_sync`
   (`sync_runs` table).
8. **Demo mode is a first-class transport**, not a UI mock: `DEMO_MODE=true` swaps the HTTP client for
   `DemoApiClient`, which serves committed static JSON in the exact API-Football envelope — so
   ingestion, DB, endpoints, and analytics run the same code paths with zero network.

## 3. Stack

| Layer | Tech |
|---|---|
| Backend | Python 3.11+ (repo venv is 3.13), FastAPI, SQLAlchemy 2.0 (mapped_column style), Pydantic v2 + pydantic-settings, Celery (worker + embedded beat), Alembic, httpx, Redis cache (optional — degrades to no-op with a logged warning) |
| Frontend | Next.js 14 App Router, React 18, TypeScript, Tailwind (design tokens as CSS variables in `globals.css` → `tailwind.config.ts`), TanStack Query v5. No external UI kit; local primitives in `src/components/ui/` |
| DB | PostgreSQL 16 (Docker); SQLite for tests and no-Docker local dev — all column types go through `app/db/base.py` (`JSONType`, `Numeric*_` variants) so both dialects work |
| Demo data | `backend/demo_data/api-football/*.json`, generated by `backend/scripts/generate_demo_data.py` (seeded, deterministic, fictional) |

## 4. How to run

```bash
# Docker (recommended)
cp .env.example .env          # defaults = demo mode, no API key
docker compose up --build     # frontend :3000, API :8000/api/v1, OpenAPI /api/docs
# backend container auto-runs `alembic upgrade head` and bootstraps demo data on an empty DB

# Backend without Docker (Windows venv paths shown; POSIX: .venv/bin/)
cd backend
python -m venv .venv && .venv/Scripts/pip install -e ".[dev]"
alembic upgrade head                          # default DATABASE_URL = sqlite:///./dev-demo.db
python -m scripts.bootstrap_demo              # ingest demo dataset (+ generate predictions)
.venv/Scripts/python -m uvicorn app.main:app --port 8000

# Frontend
cd frontend && npm install && npm run dev     # NEXT_PUBLIC_API_URL defaults to http://127.0.0.1:8000

# Checks (run manually — there is no CI in this repo)
cd backend && .venv/Scripts/python -m pytest -q && .venv/Scripts/python -m ruff check app scripts tests
cd frontend && npm test && npx tsc --noEmit && npm run build
```

Gotchas:

- **Windows sqlite URLs**: use `sqlite:///./file.db` (three slashes + relative path). The four-slash
  absolute form (`sqlite:////C:/...`) fails with "unable to open database file".
- Celery on Windows needs `--pool=solo` (already baked into the compose command).
- `pytest` must import `tests/conftest.py` before the app (it sets env vars first) — running the
  standard `pytest` binary from `backend/` handles this.
- The repo is under **git** (local checks only — there is no CI/CD), so run the checks above after
  every change and keep the suite green between commits.

## 5. Repository map

```
fut/
├── backend/
│   ├── app/
│   │   ├── api/v1/            # Routers: health, dashboard, leagues, compare, teams, players, fixtures, search
│   │   ├── core/              # Settings (pydantic-settings), logging
│   │   ├── db/                # base.py (Base, JSONType, utcnow), session.py, models/ (5 modules)
│   │   ├── schemas/           # Pydantic response models (api.py)
│   │   ├── services/
│   │   │   ├── api_football/  # Transport: client.py (ABC FootballDataProvider + ApiFootballClient),
│   │   │   │                  #   demo_client.py, cache.py, rate_limit.py, parsing.py, errors.py
│   │   │   ├── ingestion/     # Sync services (league/team/fixture/fixture_detail/players/standings/
│   │   │   │                  #   injuries/provider_predictions), normalize.py, coverage.py, sync_run.py
│   │   │   ├── analytics/     # Domain math: config.py (ALL thresholds/weights, versioned),
│   │   │   │                  #   player_form, team_form, player_rating, team_strength, comparison,
│   │   │   │                  #   insights, prediction (service), model_metrics (track record),
│   │   │   │                  #   models/ (base ABC, poisson.py with v1 + v1.1, make_prediction_model)
│   │   │   ├── maintenance.py # RetentionService: audit-table pruning (no scoring math)
│   │   │   └── provider_factory.py  # demo vs live client selection
│   │   └── workers/           # celery_app.py (beat schedule), tasks.py
│   ├── alembic/versions/      # f155b44deb1d initial schema + a7c3f9d21b54 provider_predictions
│   ├── demo_data/api-football/
│   ├── scripts/               # generate_demo_data.py, bootstrap_demo.py, sync.py (CLI)
│   └── tests/                 # conftest.py (StaticFakeClient), unit/, integration/, fixtures/api-football/
├── frontend/src/
│   ├── app/                   # layout, page (dashboard), league/[id], match/[id], player/[id],
│   │                          #   team/[id], compare/teams, compare/players, search, providers.tsx
│   ├── components/            # ui/ primitives + fixture-table, insight-card, form-badges, share-bar,
│   │                          #   animated-number, score-meter (ScoreMeter/ScoreDial/ConfidenceBadge),
│   │                          #   prediction-card (+PredictionBanner), entity-picker, search-box, feedback, status-badge
│   └── lib/                   # api.ts (apiFetch), queries.ts (all TanStack hooks), types.ts, format.ts, utils.ts
├── docs/                      # ARCHITECTURE, DATABASE, INGESTION, ANALYTICS
├── docker-compose.yml
└── .env.example               # DEMO_MODE, API_FOOTBALL_KEY, DATABASE_URL, TARGET_LEAGUE_IDS/SEASON, ...
```

## 6. Backend details

### API surface (`/api/v1`)
- `GET /health` — status, demo_mode flag, db/redis probes.
- `GET /dashboard?league&season` — live/upcoming/recent fixtures + insights + trending + per-team form.
- `GET /leagues`, `/leagues/{id}`, `/leagues/{id}/standings?season`, `/leagues/{id}/topscorers|topassists?season`, `/leagues/{id}/predictions?season` (stored default-model predictions for NS fixtures + banner), `/leagues/{id}/model-metrics?season` (stored track record + baseline; empty state, never zeros).
- `GET /teams/{id}`, `/teams/{id}/overview?season&league` (standings + stats + form + recent/upcoming + squad), `/teams/{id}/strength?season&league`, `/teams/{id}/statistics?season`.
- `GET /players/{id}`, `/players/{id}/statistics?season`, `/players/{id}/overview?season&league`, `/players/{id}/rating?season&league`.
- `GET /players/compare?a&b&season&league`, `GET /teams/compare?a&b&season&league` — rule-table claims + verdict (+ H2H for teams).
- `GET /fixtures` (filters: league/season/team/date/from/to/round/status/live; paginated), `/fixtures/live`, `/fixtures/{id}`, `/fixtures/{id}/events|lineups|statistics`, `/fixtures/{id}/prediction` (ours + labelled external + banner; idempotent on-demand generation for NS fixtures — regenerate only when the inputs hash changed — an intentional write-in-read-path), `POST /fixtures/{id}/prediction/refresh` (forced regeneration, NS only).
- `GET /search?q=` — teams, players, leagues, fixtures (min 2 chars).

**Route ordering matters**: the `compare` router is included before `teams`/`players` in
`api/v1/__init__.py` so `/players/compare` isn't swallowed by `/players/{player_id}` (FastAPI returns
422 rather than falling through to the next route).

### Analytics services (all read our own DB; version strings in `config.py`)
- `PlayerFormService.form_summary` — rolling rating windows (3/5/10), season avg, trend, match log.
- `TeamFormService.form_summary` — last-5 form string/PPG/GF-GA + season aggregates + home/away splits.
- `PlayerRatingService.rating` — composite of attack / chance_creation / finishing / progression /
  defense / consistency / recent_form from per-90 rates vs benchmarks; position profiles
  (provider codes `G/D/M/F` → GK/CB/CM/ST; GKs score defense from saves and outfield components are
  `None`); availability vs league-max appearances; small-sample shrinkage (<450 min → blend toward
  50 + `confidence: "low"`).
- `TeamStrengthService.strength` — attack/defense vs league averages (50 = average, ~100 = 2×),
  consistency from per-match points std-dev.
- `PlayerComparisonService` / `TeamComparisonService` — metric deltas vs a data-driven rule table
  (`PLAYER_COMPARISON_RULES` / `TEAM_COMPARISON_RULES`); claims only when |relative delta| ≥ rule
  threshold; overall verdict by claim count; team H2H from finished fixtures.
- `InsightService.league_insights / league_trending` — typed rule insights (win streaks, conceded
  streaks, home/away gaps, rating surges, goal streaks) + rising/falling PPG deltas.
- `PredictionService` — builds `ModelFeatures` from `TeamSeasonStatistic` (overall **and** home/away
  split rates) + finished-fixture league averages (league home/away goals per game; team GF/GA
  rates; matches played), calls the model, upserts `predictions` (unique fixture+model_version),
  writes `PredictionRun` with an inputs hash (model version + inputs — outputs never hashed),
  `refresh_league` for NS fixtures **skipping unchanged inputs**, `backfill_results` for finished
  ones, `serve_fixture` (stored when hash matches, regenerate on drift, refuse finished without a
  stored row), `refresh_fixture` (forced), `league_model_pick` (dashboard's highest-confidence
  upcoming prediction) and `external_signal` (normalized provider payload from
  `provider_predictions`).
- `ModelMetricsService` (`model_metrics.py`) — track-record scoring with leakage guard, baseline
  model, idempotent upserts into `model_metrics` (natural key model_version+league+season+metric;
  migration `b5e8f2c47a19` added league_id/season). See docs/ANALYTICS.md §6.
- `PoissonGoalModel` (`models/poisson.py`) — λ_home = league_home_avg × attack × defense-weakness
  (shrunk toward 1.0 with 5 pseudo-matches), score matrix 0..10 → 1X2, most-likely score, over/under
  2.5, BTTS, top-5 scorelines; `confidence()` from min team sample. Dixon-Coles adjustment is a
  reserved V2 hook. The model returns full precision; rounding happens at storage (Numeric columns).

### Worker
Beat schedule (when `WORKER_SCHEDULES_ENABLED=true`): `sync_live` (every `SYNC_LIVE_INTERVAL_SECONDS`,
default 30s), `sync_fixtures_all`, `sync_standings_all`, `refresh_predictions` (hourly: hash-skipped
Poisson regeneration + external-signal sweep + result backfill), `compute_model_metrics` (daily) and
`prune_retention` (daily; `PREDICTION_RUNS_RETENTION_DAYS=30`, `SYNC_RUNS_RETENTION_DAYS=90`).
`beat_schedule` lives in `app/workers/celery_app.py`. `app/services/maintenance.py` holds the
RetentionService (operational, no scoring math).

### Ingestion
Sync services wrap `FootballDataProvider` (ABC with `get_leagues/get_teams/get_players/get_fixtures/
get_fixture_* /get_standings/get_predictions/get_injuries/get_topscorers/get_topassists/
get_head_to_head`). Coverage guards skip endpoints a league doesn't cover. `normalize.py` holds
upsert helpers (natural keys = provider ids). `track_sync` audits every job.

## 7. Data model highlights

- Provider entities reuse **API-Football ids as primary keys** (leagues, teams, players, venues,
  coaches, fixtures) → re-syncs are idempotent. Internal entities (users, predictions, runs) use
  serial/UUID keys.
- `season_stats.py`: `team_season_statistics` (unique team+league+season; home/away splits),
  `player_season_statistics` (unique player+team+league+season; per-90 source stats incl. minutes,
  rating, saves; `position` stores provider codes `G`/`D`/`M`/`F`), `standings`, `injuries`,
  `transfers`, `head_to_head` (pair index).
- `analytics.py`: `predictions` (1X2 probs, expected goals, predicted score, `actual_result` +
  actual goals backfilled), `prediction_runs` (audit + inputs hash covering model version + inputs),
  `provider_predictions` (raw external payload, unique fixture), `model_metrics` (league/season
  scoped, unique on model_version+league+season+metric — migration `b5e8f2c47a19`), plus **empty V2
  tables** (`elo_ratings`, `features_team`, `features_player`, `simulation_runs/results`,
  `analytics_reports`).
- `platform.py`: `users`, `favorites` (Phase 6), `sync_runs`.
- IDs to know: **demo world** league `9001` "Demo Super League", teams `910x`, players `90xxx`,
  fixtures `9000xx` (upcoming `900029`–`900040` have provider-prediction JSONs). **Test world**
  league `42`, teams `101–104` (Alpha FC…), players `201–204`, fixtures `501–508` (501 FT 2-1,
  503 live, 504 NS with `predictions_fixture_504.json`).

## 8. Frontend details

- Data access is **TanStack Query only** (`lib/queries.ts`); `apiFetch` prefixes
  `NEXT_PUBLIC_API_URL` (default `http://127.0.0.1:8000`). Types in `lib/types.ts` mirror API payloads.
- State lives in the URL (search params): tabs, season, compare subjects (`?a=&b=&season=`).
- Live data polls on intervals only while `is_live` (dashboard 30s, fixture detail 15s).
- Design tokens: CSS variables in `app/globals.css` mapped in `tailwind.config.ts` — surfaces
  (`bg-surface`, `bg-surface-2`, `border-line`, `text-muted`, `text-faint`), accent
  (`text-accent`, `bg-accent`), semantic (`text-positive/negative/warning`), `num` class for
  `tabular-nums`. `orDash()` renders N/A. Motion only as transitions/counters, always behind
  `prefers-reduced-motion`.
- **Critical**: `src/app/layout.tsx` must `import "./globals.css"` — this import was once missing and
  the entire app rendered unstyled; it was found only via browser screenshot, not tests.
- Compare pages use `EntityPicker` (search-driven select) and render claims/metrics/H2H.

## 9. Testing conventions

- `tests/conftest.py` sets env (SQLite file, `DEMO_MODE=false`, schedules off) **before** app imports,
  creates/drops schema per test, and provides `StaticFakeClient` (canned envelopes from
  `tests/fixtures/api-football/`) plus `client` (TestClient with lifespan) and `fake_provider` fixtures.
- `tests/integration/test_ingestion_roundtrip.py::ingest_everything` is the standard data loader for
  integration tests (leagues → teams → fixtures → standings → fixture 501 detail → players → injuries).
- Unit tests cover parsing, coverage, rate limiting, cache (fakeredis), client retry/batching
  (httpx MockTransport), demo client filters, Poisson math (both model versions, simplex,
  shrinkage, Dixon-Coles), metric math (hand-computed) and the worker/retention/metrics services.
- Ruff line length 120; `from __future__ import annotations` everywhere; type hints throughout.

## 10. Current backlog (assessed 2026-10, after hardening pass)

The previously-listed items (model-quality loop, payload gaps, refresh efficiency, team-strength
consistency scope, lineups N+1, worker-task test, league predictions UI, dashboard/compare product
surfaces, frontend tests, V1.5 model refinements) are all **done** — see git history. What remains:

1. **Default-model decision**: `poisson-v1.1` is implemented but not the default; flip
   `DEFAULT_PREDICTION_MODEL_VERSION` once it beats `poisson-v1` on log-loss/Brier in
   `model_metrics` over a meaningful sample of real backfilled predictions (demo data is too small
   and not walk-forward clean to decide).
2. **Walk-forward backtest harness**: features currently use whole-season aggregates; a
   strictly-prior-per-fixture feature builder would enable clean V2 model comparisons.
3. **Calibration metrics** (reliability bins) — the `model_metrics` metric column already
   anticipates `calibration_*` values.
4. **Playwright smoke over demo mode** (optional; vitest unit coverage exists).
5. **Phase 6**: auth + favorites endpoints (schema ready).
6. **V2**: Elo/LightGBM/ensembles behind `PredictionModel`, Monte Carlo simulation, scouting,
   reports, personalized dashboard.

## 11. Style notes for new code

- Backend: match existing idioms — thin routers, services return plain dicts, `LookupError` → 404 in
  routers, `PredictionNotPossible` → 404, docstrings cite spec sections, comments explain constraints
  (not narrate code). New tables need both a model in `db/models/` and an Alembic migration (tests get
  schema from `Base.metadata.create_all`).
- Frontend: client components with `"use client"` when hooks are used; fetch only through
  `lib/queries.ts` hooks; semantic tables with `<caption class="sr-only">`; every list has
  loading/empty/error states from `components/feedback`.
