# Football Intelligence

A full-stack football analytics and match prediction platform built on **API-Football v3**. It ingests competition data into PostgreSQL, serves a FastAPI read API, renders a Next.js dashboard, computes explainable player and team ratings, and runs a Poisson match-prediction engine with tracked evaluation metrics.

## Features

- **Data Ingestion & Caching**: Rate-limited API-Football v3 client with exponential backoff, fixture batching (`ids=`), Redis response caching with per-endpoint TTLs, coverage-aware sync services, idempotent natural-key upserts, and `sync_runs` audit logging.
- **Demo Mode**: First-class `DEMO_MODE=true` transport (`DemoApiClient`) serving a seeded, fictional dataset ("Demo Super League") through the exact same ingestion, database, API, and analytics code paths with zero network calls.
- **Core Surfaces**: Matchday dashboard (live, upcoming, recent results, trending form, rule-based insights, model pick), league pages (standings, top scorers/assists, predictions, track record), match center (timeline, team stats, line-ups, predictions), team and player profiles, global search, and side-by-side team/player comparisons.
- **Explainable Analytics**: Versioned scoring services (`backend/app/services/analytics/`) for rolling player/team form, position-profiled player ratings (`player-score-v1`), league-normalized team strength (`team-score-v2`), deterministic rule-table comparisons (`comparison-thresholds-v1`), and rule-based league insights (`insight-rules-v1`).
- **Poisson Prediction Engine & Track Record**: `PoissonGoalModel` (`poisson-v1`) and `PoissonSplitGoalModel` (`poisson-v1.1` with venue splits and Dixon-Coles adjustment), audited `prediction_runs` with inputs-hash deduplication, backfilled `actual_result` ground truth, strict separation of provider `/predictions` as an "External signal" card, and `ModelMetricsService` (`model-metrics-v1`) scoring accuracy, log-loss, and Brier score against a naive frequency baseline (`baseline-frequency-v1`).

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.11+, FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic, Celery (worker + beat), httpx, Redis |
| Frontend | Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS, TanStack Query v5 |
| Database | PostgreSQL 16 (Docker / production), SQLite (tests and local dev without Docker) |
| Testing & Lint | pytest (101 backend tests), Ruff, Vitest + Testing Library (11 frontend tests), TypeScript |

## Architecture Overview

1. **Quota-Protection Boundary**: The browser never calls API-Football. Only the Celery worker and explicit CLI syncs (`python -m scripts.sync`) import the provider client. All HTTP endpoints read exclusively from PostgreSQL and Redis.
2. **No Fabricated Data**: Missing provider fields are stored as `NULL` and rendered as `N/A` or `-` in the UI. Analytics components with missing inputs are excluded from weighted means and renormalized.
3. **Versioned Math**: All weights, thresholds, and model versions live in `backend/app/services/analytics/config.py`. Changing scoring logic requires bumping the corresponding version string.
4. **Honest Predictions**: Every prediction surface displays the fixed probabilistic disclaimer banner and keeps third-party `/predictions` payloads separate from model outputs.

For deeper documentation, see:
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/DATABASE.md](docs/DATABASE.md)
- [docs/INGESTION.md](docs/INGESTION.md)
- [docs/ANALYTICS.md](docs/ANALYTICS.md)

## Quickstart

### Option 1: Docker Compose (Recommended)

```bash
cp .env.example .env
docker compose up --build
```

| Service | URL |
|---|---|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000/api/v1 |
| OpenAPI Docs | http://localhost:8000/api/docs |

On startup, the backend runs `alembic upgrade head` and automatically ingests the demo dataset when the database is empty and `DEMO_MODE=true`.

### Option 2: Local Development (Without Docker)

Requires Python 3.11+ and Node.js 20+.

```bash
# 1. Backend
cd backend
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"      # POSIX: .venv/bin/pip install -e ".[dev]"
alembic upgrade head                        # defaults to sqlite:///./dev-demo.db
python -m scripts.bootstrap_demo            # ingest demo dataset and generate predictions
.venv/Scripts/python -m uvicorn app.main:app --port 8000

# 2. Frontend (in a second terminal)
cd frontend
npm install
NEXT_PUBLIC_DEMO_MODE=true npm run dev
```

Notes for local development:
- Redis is optional; if unreachable (or if `CACHE_DISABLED=true`), caching degrades gracefully to a no-op with a logged warning.
- Next.js only reads `.env*` files inside `frontend/`. If running outside Docker with custom `NEXT_PUBLIC_*` values, set them in `frontend/.env.local` or pass them inline.
- On Windows, SQLite URLs must use the three-slash relative form (`sqlite:///./dev-demo.db`), and Celery requires `--pool=solo`.

### Option 3: Live API-Football Ingestion

1. Obtain an API key from [api-football.com](https://www.api-football.com/). Set `API_FOOTBALL_RPM` to match your plan's rate limit (free plan default: `10`).
2. Update `.env`:
   ```env
   DEMO_MODE=false
   API_FOOTBALL_KEY=your_api_key
   TARGET_LEAGUE_IDS=39
   TARGET_SEASON=2026
   NEXT_PUBLIC_DEMO_MODE=false
   ```
3. Run an initial sync, then let the Celery worker handle scheduled updates:
   ```bash
   cd backend
   python -m scripts.sync leagues --current
   python -m scripts.sync teams --league 39 --season 2026
   python -m scripts.sync fixtures --league 39 --season 2026
   python -m scripts.sync standings --league 39 --season 2026
   python -m scripts.sync fixture --id <fixture_id>
   python -m scripts.sync predictions --league 39 --season 2026
   python -m scripts.sync metrics --league 39 --season 2026
   ```

## Environment Variables

See [.env.example](.env.example) for the complete list of configuration keys.

- **Server-only**: `API_FOOTBALL_KEY`, `DATABASE_URL`, `REDIS_URL`, `CACHE_DISABLED`, `JWT_SECRET`, `TARGET_LEAGUE_IDS`, `TARGET_SEASON`, retention settings, and cache TTLs.
- **Client-exposed**: `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_DEMO_MODE`.

Never commit `.env` or real API keys to version control.

## Testing & Verification

All tests run offline without network access or an API key (SQLite + static fake provider on the backend; Vitest + Testing Library on the frontend).

```bash
# Backend tests & lint
cd backend
.venv/Scripts/python -m pytest -q
.venv/Scripts/python -m ruff check app scripts tests

# Frontend tests, typecheck & production build
cd frontend
npm test
npx tsc --noEmit
npm run build
```

## Limitations

- Football outcomes are inherently stochastic. Model probabilities are estimates calibrated from historical match results and team scoring rates, not guarantees.
- `poisson-v1` uses team season scoring/conceding averages with shrinkage toward the league mean (`POISSON_SHRINKAGE_MATCHES = 5.0`); it does not currently incorporate xG, tactical setups, or live injury/lineup news.
- Track-record metrics (`model-metrics-v1`) apply a strict pre-kickoff leakage guard and flag samples below 30 scored predictions as indicative only.
- Missing statistics reflect actual coverage gaps from the upstream competition feed rather than application errors.

## TODO & Suggested Improvements

### Product & Hardening
- [ ] **Phase 6 (Auth & Favorites)**: Implement user registration/login endpoints (`JWT_SECRET` is reserved) and `/favorites` endpoints backed by the existing `users` and `favorites` tables.
- [ ] **Default Model Promotion**: Evaluate `poisson-v1.1` (venue splits + Dixon-Coles) against `poisson-v1` on a large sample of real, leak-free backfilled predictions before changing `DEFAULT_PREDICTION_MODEL_VERSION`.
- [ ] **Walk-Forward Backtest Harness**: Build a strictly prior-per-fixture feature builder (using only pre-match data rather than end-of-season aggregates) to benchmark V2 models fairly.
- [ ] **Calibration Metrics**: Implement reliability-bin calibration metrics (`calibration_*`) in `ModelMetricsService` and display calibration curves on the league Track Record tab.
- [ ] **Clean-Clone Docker Verification**: Add an automated end-to-end smoke check (e.g., Playwright over Docker Compose demo mode) verifying all core routes and styles render cleanly.

### Architecture, Performance & UX
- [ ] **Schema Indexes & Query Tuning**: Add a dedicated `fixture_id` column (or indexed lookup) on `prediction_runs` instead of scanning JSON `params` in Python for inputs-hash checks, and add `GET /api/v1/fixtures` pagination in SQL (`LIMIT`/`OFFSET`) rather than loading all matching rows before slicing.
- [ ] **Cache Analytics Endpoints in Redis**: Cache expensive read aggregates (`GET /dashboard`, `GET /leagues/{id}/standings`, `GET /teams/{id}/strength`) with short TTLs invalidated on sync completion.
- [ ] **League Discovery UI**: Add a leagues directory page (`/leagues`) or dropdown switcher on the dashboard so users with multiple `TARGET_LEAGUE_IDS` can switch competitions directly from the UI.
- [ ] **V2 Modeling & Simulation**: Implement Elo ratings, gradient-boosted/ensemble models behind `PredictionModel`, Monte Carlo season simulations (`simulation_runs`), and exportable analytics reports (`analytics_reports`).
