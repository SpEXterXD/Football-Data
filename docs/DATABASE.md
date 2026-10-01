# Database schema — PostgreSQL

The **full schema (spec §12), including V2-only tables, is created in Phase 1** — empty tables for V2 consumers are intentional so later phases need no disruptive migrations.

Conventions:

- All tables live in `backend/app/db/models/` (SQLAlchemy 2.0 `Mapped[]` style) with one Alembic revision (`0001_initial`).
- API-sourced entities use the **API-Football id as primary key** (`leagues`, `teams`, `players`, `coaches`, `fixtures`) so re-syncs are naturally idempotent. Internal entities (`users`, `predictions`, …) use generated keys (UUID / serial).
- `JSONB` columns are declared as `JSONB().with_variant(JSON(), "sqlite")` so the same models run on PostgreSQL (prod) and SQLite (tests / no-Docker local dev).
- Every `updated_at`/`computed_at` is `DateTime(timezone=True)`.
- Idempotency: every ingestible row has a unique constraint matching its natural key; sync services upsert on those keys (spec §12).

## Core entities

| Table | Purpose | Natural key / uniqueness |
|---|---|---|
| `leagues` | Competitions + **coverage JSONB** (drives coverage-aware ingestion) | `id` (API) |
| `seasons` | League seasons (`year`, start/end, `is_current`, per-season coverage) | unique `(league_id, year)` |
| `venues` | Stadium master data | `id` (API; synthetic ≥ 10_000_000 when API id missing) |
| `teams` | Clubs/national teams | `id` (API) |
| `coaches` | Manager master data + career JSONB | `id` (API) |
| `players` | Player master data (demographics only; stats live in season/fixture tables) | `id` (API) |

## Fixtures & match detail

| Table | Purpose | Uniqueness / indexes |
|---|---|---|
| `fixtures` | One row per match: date/status/goals/score halves, venue denorm (`venue_name`, `venue_city` — always displayable), `round`, `is_live` derived boolean | pk `id` (API); idx on `(league_id, season)`, `date_utc`, `status_short`, `is_live`, `home_team_id`, `away_team_id` |
| `fixture_events` | Goals/cards/subs/var timeline | unique `(fixture_id, event_index)` (spec §12) |
| `fixture_lineups` | Per-team lineup header (formation, coach, colors) | unique `(fixture_id, team_id)` |
| `fixture_lineup_players` | Starting XI + bench rows (`is_starter`, shirt number, grid) | unique `(fixture_id, team_id, player_id)` |
| `fixture_statistics` | Per-team match stats, normalized rows (`stat_type`, `stat_value` as API string) | unique `(fixture_id, team_id, stat_type)` |
| `fixture_player_statistics` | Per-player per-fixture stats — wide columns for analytics-critical fields (minutes, rating, goals, assists, shots, passes, duels, dribbles, cards, penalties) | unique `(fixture_id, team_id, player_id)`; idx `player_id` |

## Season aggregates & reference data

| Table | Purpose | Uniqueness |
|---|---|---|
| `team_season_statistics` | Played/W-D-L/GF-GA + home/away splits + `form` (seeded from standings, later augmented) | `(team_id, league_id, season)` |
| `player_season_statistics` | Appearances/minutes/rating + per-stat totals (mirrors API-Football player statistics block) | `(player_id, team_id, league_id, season)` |
| `standings` | Full table rows incl. rank, points, form, group, description | `(league_id, season, team_id)`; idx `(league_id, season, rank)` |
| `injuries` | Player unavailability (fixture-scoped where API provides) | idx `fixture_id` |
| `transfers` | Player transfer history (records JSONB) — **V2 data, table built now** | `player_id` |
| `head_to_head` | Pair→fixture index for fast H2H lookups | unique `fixture_id` |

## Provider data (external signal)

| Table | Purpose |
|---|---|
| `provider_predictions` | Raw API-Football `/predictions` payload per fixture (unique `fixture_id`), synced by the worker only — rendered as the labelled "External signal" card, never merged with our model output |

## Analytics & ML (V1 Poisson writes `predictions`; the rest are V2 consumers — built empty now)

| Table | Purpose |
|---|---|
| `elo_ratings` | Team Elo snapshots (V2) |
| `features_team` / `features_player` | Materialized feature vectors keyed by `feature_version` — unique `(subject, league_id, season, feature_version)` so feature evolution never destroys reproducibility |
| `predictions` | **V1 (Poisson) writes here** per spec §13: `model_version`, 1X2 probabilities, expected goals, predicted score, `generated_at`, `actual_result` (+actual goals) — unique `(fixture_id, model_version)` |
| `prediction_runs` | Audit of every prediction batch (model/feature version, params JSONB, status) |
| `model_metrics` | Backtest/evaluation metrics (log loss, Brier, …) with eval window — V2 |
| `simulation_runs` / `simulation_results` | Monte Carlo league sims (V2) |
| `analytics_reports` | Generated report payloads (V2) |

## Platform

| Table | Purpose |
|---|---|
| `users` | Accounts (UUID pk, `password_hash`) — endpoints land in Phase 6 |
| `favorites` | Favorite teams/players/leagues per user — unique `(user_id, entity_type, entity_id)` |
| `sync_runs` | Ingestion audit log: job name, params, status, stats JSONB, timings (supports observability + coverage-skip logging) |

## Migration policy

- `alembic upgrade head` runs as the backend container's pre-start command; locally `cd backend && alembic upgrade head`.
- Score/feature/prediction reproducibility comes from versioned rows (`weights_version`, `feature_version`, `model_version`) — **never** in-place rewrites of historical scores.
