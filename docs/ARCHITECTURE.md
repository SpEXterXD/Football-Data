# Architecture — Football Intelligence

Status: **Phases 1–5 implemented** (Infrastructure, Data layer, Core UI, Analytics, Prediction). Phase 6 (auth + favorites) and V2 (ensemble models, backtesting, simulation) are sequenced in the master spec and not yet built. See `README.md` → "What is NOT built yet".

## 1. System overview

```
                        ┌──────────────────────────────┐
                        │        API-Football v3       │
                        │  (external, quota-limited)   │
                        └──────────────▲───────────────┘
                                       │ HTTPS (server-side only)
                        ┌──────────────┴───────────────┐
                        │     Background worker        │
                        │  Celery worker + beat        │
                        │  sync_leagues / sync_teams / │
                        │  sync_fixtures / sync_       │
                        │  standings / sync_live       │
                        └──────┬───────────────┬───────┘
                               │ upserts       │ reads/writes cache
┌──────────────┐   HTTP  ┌─────▼───────────────▼───────┐      ┌──────────────┐
│   Next.js    │────────▶│        FastAPI backend      │─────▶│    Redis     │
│  frontend    │◀────────│  /api/v1/* · caching layer  │      │ namespaced   │
│ (browser)    │  JSON   │  ingestion · analytics ·    │      │ keys + TTLs  │
└──────────────┘         │  predictions (poisson-v1)   │      └──────────────┘
                         └─────┬───────────────────────┘
                               │ SQLAlchemy / Alembic
                        ┌──────▼──────────────┐
                        │      PostgreSQL     │
                        │  normalized schema  │
                        └─────────────────────┘
```

Analytics services live in `services/analytics` (form, insights, ratings, strength, comparisons, prediction); their design contracts are in `docs/ANALYTICS.md`.

## 2. Components

| Component | Tech | Responsibility |
|---|---|---|
| Frontend | Next.js 14 (App Router), Tailwind, shadcn-style primitives, TanStack Query | Rendering, dense analytics UI, client-side caching via TanStack Query |
| Backend API | FastAPI, SQLAlchemy 2.0, Pydantic v2 | Read endpoints (`/api/v1/*`), ingestion orchestration, caching, analytics + prediction services |
| Database | PostgreSQL 16 (SQLite for tests/local no-Docker dev) | Normalized football data, analytics aggregates, predictions |
| Cache | Redis 7 | API-Football response cache with per-endpoint TTLs, (later: live-fixture hot cache) |
| Worker | Celery worker + embedded beat | Scheduled syncs against API-Football; only process allowed to call the external API |
| Demo mode | `DemoApiClient` reading static JSON | Whole pipeline runs with **zero API-Football calls** |

## 3. Hard rules enforced by this architecture

1. **The browser never talks to API-Football.** Only the worker process (and the backend, for explicitly-triggered sync scripts) imports the API-Football client. Read endpoints serve from PostgreSQL/Redis only. This is the quota-protection boundary.
2. **Live updates are polling only.** Worker polls live fixtures on a fixed interval (`SYNC_LIVE_INTERVAL_SECONDS`, default 30s) while any fixture is in play; the frontend re-fetches from our API on its own poll interval. No WebSockets (deferred per spec §4).
3. **Never fabricate football data.** Missing fields render as N/A in the UI; ingestion stores `NULL`s, never zeros-invented values. Demo mode ships a clearly-labelled fictional dataset so the demo never masquerades as real data.
4. **Demo mode is a first-class data source, not a mock layer in the UI.** `DEMO_MODE=true` swaps the API-Football transport for `DemoApiClient`, which serves static JSON in the exact API-Football response envelope. Ingestion, normalization, DB, and endpoints are the same code paths as live mode.

## 4. Request flows

**Read path (normal page load):** Browser → Next.js page → TanStack Query → `GET /api/v1/...` (FastAPI) → SQLAlchemy query on PostgreSQL → JSON. FastAPI never proxies to API-Football at request time.

**Live match path:** Celery beat fires `sync_live` every 30s → task checks `fixtures.is_live` → if any live, `GET /fixtures?live=all` (+ per-fixture events/statistics where coverage allows) → upsert DB → frontend polls `GET /api/v1/fixtures/live` every ~15s (configurable per-surface). When a fixture reaches a terminal status the worker stops including it and refreshes season aggregates (Phase 4+).

**Ingestion path:** beat schedule or manual `python -m scripts.sync <thing>` → sync service → `ApiFootballClient` (Redis cache → rate limiter → HTTPS) → normalization → idempotent upserts → `sync_runs` audit row.

**Prediction path:** the worker (`refresh_predictions`, hourly) generates Poisson predictions for not-started fixtures — skipping fixtures whose inputs hash (model version + feature inputs) is unchanged — syncs the provider's external signal into `provider_predictions`, and backfills `actual_result` for finished fixtures. `compute_model_metrics` (daily) scores the stored predictions into `model_metrics`; `prune_retention` (daily) bounds the audit tables. The read API serves stored predictions; `GET /fixtures/{id}/prediction` generates on demand for not-started fixtures when no stored prediction matches the current inputs hash — an **intentional trade-off**: a GET triggers an audited DB write for fresh fixtures, keeping the demo path zero-config; repeat calls with unchanged data are read-only, and `POST /fixtures/{id}/prediction/refresh` forces regeneration.

**Demo path:** identical, but the client is `DemoApiClient` (reads `backend/demo_data/api-football/*.json`) and the cache/rate-limiter are bypassed. `scripts/bootstrap_demo.py` (also run automatically at backend startup when the DB is empty) ingests the demo dataset into PostgreSQL so every endpoint works immediately.

## 5. Folder structure

```
fut/
├── backend/
│   ├── app/
│   │   ├── api/v1/            # HTTP routers (thin: parse → service → serialize)
│   │   ├── core/              # Settings, logging
│   │   ├── db/                # Base, session, models/ (full §12 schema)
│   │   ├── schemas/           # Pydantic response models
│   │   ├── services/
│   │   │   ├── api_football/  # Transport layer: client, demo client, cache, rate limit, response schemas
│   │   │   ├── ingestion/     # Normalization + idempotent upserts, coverage guards, provider-predictions sync
│   │   │   └── analytics/     # Domain math: form, insights, ratings, strength, comparisons, prediction (+ models/)
│   │   └── workers/           # Celery app + scheduled tasks (syncs, refresh_predictions)
│   ├── alembic/               # Migrations (full schema incl. V2 tables)
│   ├── demo_data/api-football/# Static demo dataset (generated, committed)
│   ├── scripts/               # generate_demo_data, bootstrap_demo, sync CLI
│   └── tests/                 # unit + integration; tests/fixtures/api-football/
├── frontend/
│   └── src/                   # app/, components/ui/, lib/ (api client, queries)
├── docs/                      # this file + DATABASE, INGESTION, ANALYTICS
├── docker-compose.yml         # db, redis, backend, worker, frontend
└── .env.example
```

Ingestion / analytics / ML concerns stay separated: transport (`services/api_football`) knows HTTP, `services/ingestion` knows persistence, `services/analytics` knows only domain math, and prediction models live behind the `PredictionModel` ABC (`services/analytics/models/` — Poisson is the first implementation; Elo/LightGBM/ensembles slot in for V2, see `docs/ANALYTICS.md`). Nothing above the service layer does scoring math inline.

## 6. Frontend architecture (current + planned)

- App Router; data via TanStack Query only (no duplicated fetch logic); API base from `NEXT_PUBLIC_API_URL`.
- Design tokens are CSS variables in `src/app/globals.css` mapped through `tailwind.config.ts` — no default shadcn palette; dense/low-motion register per spec §5.1 dials.
- Motion is limited to number counters / bar fills on live data, always behind `prefers-reduced-motion`.
- All list/timeline rendering uses semantic tables/lists, `tabular-nums`, `Intl.*` formatting, URL-carried filter state.
- Analytics surfaces: player Rating tab, team Strength card, match Prediction tab (model + labelled external signal + fixed banner), `/compare/teams` & `/compare/players` with URL-carried subjects, `/search` full page.

## 7. Configuration & secrets

Single `.env` at repo root consumed by `docker compose`; backend reads env directly (`pydantic-settings`). Secrets (`API_FOOTBALL_KEY`, `DATABASE_URL`, `JWT_SECRET`, Redis credentials) are server-side only; the frontend only ever receives `NEXT_PUBLIC_API_URL` / `NEXT_PUBLIC_DEMO_MODE`. See `.env.example` and `docs/INGESTION.md` for the full list.

## 8. Environments

| | Demo (default) | Live |
|---|---|---|
| `DEMO_MODE` | `true` | `false` |
| Data source | static JSON in repo | API-Football (worker only) |
| API key required | no | yes |
| Redis required | optional (cache disabled gracefully) | yes |
| Bootstrap | demo dataset ingested on empty DB | `python -m scripts.sync leagues` + per-league syncs |
