# API-Football integration & ingestion design

Provider: **API-Football v3** (`https://v3.football.api-sports.io`). All access is server-side (worker process / explicit CLI). The browser never calls the provider.

## 1. Transport (`backend/app/services/api_football/client.py`)

- Auth: `x-apisports-key` header (value of `API_FOOTBALL_KEY`).
- Response envelope: `{ get, parameters, errors, results, paging, response[] }`. `errors` is `[]`/`{}` on success; a non-empty dict/list (or non-2xx) raises `ApiFootballError`.
- **Rate limiting**: client-side token interval `60 / API_FOOTBALL_RPM` seconds between requests (default 10 rpm = free plan; raise for paid plans). Honor `Retry-After` on HTTP 429.
- **Retries**: exponential backoff on 429/5xx/timeouts, max `API_FOOTBALL_MAX_RETRIES` (default 3). No retry on 4xx logic errors.
- **Batching**: `get_fixtures_by_ids(ids)` uses the `ids=` parameter (`id1-id2-...`) in chunks of 20 — bulk historical pulls never loop one-by-one where the API supports batching.

> **Cadence/limits are documented as configurable defaults** (`API_FOOTBALL_RPM`, cache TTLs below). The provider docs page blocks automated verification, so before running a live sync on a paid plan, confirm current values at https://www.api-football.com/documentation-v3. Nothing hard-codes a blind guess as unchangeable: every value is an env-tunable setting.

## 2. Caching (Redis, spec §11)

`ResponseCache` wraps every client GET: key = `af:v1:<endpoint>:<sha1(canonical params)>`, TTL by endpoint family:

| Family | Setting | Default | Rationale |
|---|---|---|---|
| `fixtures?live=` | `CACHE_TTL_FIXTURES_LIVE` | 15 s | provider live cadence (~15 s) |
| `fixtures/events|statistics|players` (in-play) | `CACHE_TTL_FIXTURE_EVENTS` / `_STATISTICS` / `_PLAYERS` | 60 s | same live cadence family |
| `fixtures/lineups` | `CACHE_TTL_FIXTURE_LINEUPS` | 300 s | lineups settle ~20 min pre-KO |
| `fixtures` (historical/season) | `CACHE_TTL_FIXTURES` | 900 s | finished matches are immutable; short TTL still bounds season re-syncs |
| `standings` | `CACHE_TTL_STANDINGS` | 3600 s | provider refreshes hourly outside live windows |
| `leagues` / `teams` / `players` | `CACHE_TTL_LEAGUES` / `_TEAMS` / `_PLAYERS` | 86 400 s | slow-changing master data |
| `predictions` (provider signal) | `CACHE_TTL_PREDICTIONS` | 3600 s | provider recomputes on lineup news |
| anything else | `CACHE_DEFAULT_TTL` | 600 s | never cache indefinitely |

If Redis is unreachable the client logs once and **passes through uncached** (demo mode and first-run local dev never hard-require Redis).

## 3. Coverage-aware ingestion (`services/ingestion/coverage.py`)

`leagues.seasons[].coverage` (stored on `leagues.coverage` + `seasons.coverage`) gates every optional sub-resource:

| Feature wanted | Coverage flag required | Behaviour when missing |
|---|---|---|
| Timeline events | `fixtures.events` | skip + log to `sync_runs.stats.skipped`, continue sync |
| Lineups | `fixtures.lineups` | skip + log |
| Team match stats | `fixtures.statistics_fixtures` | skip + log |
| Player match stats | `fixtures.statistics_players` | skip + log |
| Standings | `standings` | skip + log |
| Provider predictions | `predictions` | skip + log |

Skips are **graceful by design** (log + recorded stat, never a raised error), so UI surfaces render N/A instead of failing.

## 4. Sync services (`services/ingestion/`)

Each service is idempotent (upsert on natural keys) and records a `sync_runs` row (status, counts, skips, timing).

| Service | API calls | Upserts |
|---|---|---|
| `LeagueSyncService` | `GET /leagues` (+filters) | `leagues`, `seasons` (+coverage) |
| `TeamSyncService(league, season)` | `GET /teams?league&season` | `teams`, `venues` |
| `FixtureSyncService(league, season)` | `GET /fixtures?league&season` | `fixtures` (+placeholder teams if needed) |
| `LiveFixtureSync` | `GET /fixtures?live=all` | live fixtures + statuses; per-fixture details per coverage (Phase 3 wires UI polling) |
| `StandingsSyncService(league, season)` | `GET /standings?league&season` | `standings`, `team_season_statistics` baseline |
| `FixtureDetailSyncService(fixture_id)` | events / lineups / statistics / players | `fixture_events`, `fixture_lineups(+players)`, `fixture_statistics`, `fixture_player_statistics`; ensures `players`/`coaches` rows exist before FK insert |
| `PlayersSyncService(team, season)` | `GET /players?team&season` | `players`, `player_season_statistics` |

Unknown/garbled values normalize to `NULL` (never 0), per the no-fabrication rule.

## 5. Scheduled jobs (worker; spec §14)

Shipped Celery beat tasks (`backend/app/workers/`): `sync_leagues`, `sync_teams`, `sync_fixtures`, `sync_standings`, `sync_live` (self-gating: exits immediately when no fixture `is_live`), `refresh_predictions` (hourly: Poisson regeneration for not-started fixtures — skipping unchanged-inputs hashes — plus the provider external-signal sweep and `actual_result` backfill), `compute_model_metrics` (daily track-record scoring) and `prune_retention` (daily audit-table pruning; see `PREDICTION_RUNS_RETENTION_DAYS` / `SYNC_RUNS_RETENTION_DAYS`). Target competitions come from `TARGET_LEAGUE_IDS` + `TARGET_SEASON` env (demo default: league 9001/2026). The same jobs are available ad hoc via `python -m scripts.sync` (`leagues`, `teams`, `fixtures`, `standings`, `fixture`, `predictions`, `metrics`, `live`). V2 jobs (features, Elo, ensemble predictions, simulations) are deferred by design (spec §3/§14.2).

## 6. Demo mode

`DemoApiClient` implements the same `get(path, params)` surface as the live client and serves `backend/demo_data/api-football/*.json` — a deterministic, seeded, **fictional** 10-team league ("Demo Super League", id 9001, season 2026) with 90 fixtures whose statuses are computed relative to a fixed reference date (last completed round + in-play round + future rounds), including events/lineups/statistics/player-stats for recent & live fixtures, standings, top scorers, injuries and provider-shaped predictions. It filters in memory by the same parameters the live API accepts (id, league, season, team, date, live, status, last, next, round, ids) and returns the identical response envelope — so ingestion, DB and endpoints exercise the real code paths with zero external calls.

Regenerate with `python -m scripts.generate_demo_data` (seeded; output is committed for reproducibility).

## 7. Test fixtures

`backend/tests/fixtures/api-football/` holds small hand-written responses (league, teams, fixtures, standings, events, lineups, statistics, player-stats, predictions) served by a static fake client in tests — the suite never requires a live key (spec §16).
