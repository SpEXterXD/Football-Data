import { useQuery } from "@tanstack/react-query";

import { apiFetch } from "./api";
import type {
  DashboardPayload,
  Fixture,
  FixtureEvent,
  FixturePrediction,
  League,
  LeagueModelMetrics,
  LeaguePredictionRow,
  Lineup,
  Paged,
  PlayerComparison,
  PlayerOverview,
  PlayerRating,
  SearchHit,
  StandingsRow,
  TeamComparison,
  TeamMatchStats,
  TeamOverview,
  TeamStrength,
  TopPlayer,
} from "./types";

const LIVE_STATUSES = new Set(["1H", "HT", "2H", "ET", "BT", "P", "LIVE"]);

export function useDashboard(league?: number, season?: number) {
  const params = new URLSearchParams();
  if (league) params.set("league", String(league));
  if (season) params.set("season", String(season));
  const qs = params.toString();
  return useQuery({
    queryKey: ["dashboard", league, season],
    queryFn: () => apiFetch<DashboardPayload>(`/api/v1/dashboard${qs ? `?${qs}` : ""}`),
    refetchInterval: (query) => ((query.state.data?.live.total ?? 0) > 0 ? 30_000 : false),
  });
}

export function useFixture(fixtureId: string) {
  return useQuery({
    queryKey: ["fixture", fixtureId],
    queryFn: () => apiFetch<Fixture>(`/api/v1/fixtures/${fixtureId}`),
    refetchInterval: (query) => (query.state.data?.is_live ? 15_000 : false),
  });
}

export function useFixtureEvents(fixtureId: string, isLive: boolean, enabled = true) {
  return useQuery({
    queryKey: ["fixture", fixtureId, "events"],
    queryFn: () =>
      apiFetch<{ results: FixtureEvent[]; total: number }>(`/api/v1/fixtures/${fixtureId}/events`),
    enabled,
    refetchInterval: enabled && isLive ? 15_000 : false,
  });
}

export function useFixtureLineups(fixtureId: string, isLive: boolean, enabled = true) {
  return useQuery({
    queryKey: ["fixture", fixtureId, "lineups"],
    queryFn: () => apiFetch<{ results: Lineup[]; total: number }>(`/api/v1/fixtures/${fixtureId}/lineups`),
    enabled,
    refetchInterval: enabled && isLive ? 30_000 : false,
  });
}

export function useFixtureStatistics(fixtureId: string, isLive: boolean, enabled = true) {
  return useQuery({
    queryKey: ["fixture", fixtureId, "statistics"],
    queryFn: () =>
      apiFetch<{ results: TeamMatchStats[]; total: number }>(`/api/v1/fixtures/${fixtureId}/statistics`),
    enabled,
    refetchInterval: enabled && isLive ? 15_000 : false,
  });
}

export function useTeamOverview(teamId: string, season?: number) {
  return useQuery({
    queryKey: ["team", teamId, "overview", season ?? null],
    queryFn: () => apiFetch<TeamOverview>(`/api/v1/teams/${teamId}/overview${season ? `?season=${season}` : ""}`),
  });
}

export function usePlayerOverview(playerId: string, season?: number) {
  return useQuery({
    queryKey: ["player", playerId, "overview", season ?? null],
    queryFn: () =>
      apiFetch<PlayerOverview>(`/api/v1/players/${playerId}/overview${season ? `?season=${season}` : ""}`),
  });
}

export function useLeague(leagueId: string) {
  return useQuery({
    queryKey: ["league", leagueId],
    queryFn: () => apiFetch<League>(`/api/v1/leagues/${leagueId}`),
  });
}

export function useLeagueStandings(leagueId: string, season: number, enabled = true) {
  return useQuery({
    queryKey: ["league", leagueId, "standings", season],
    queryFn: () =>
      apiFetch<{ results: StandingsRow[]; total: number }>(
        `/api/v1/leagues/${leagueId}/standings?season=${season}`
      ),
    enabled: enabled && Number.isFinite(season),
  });
}

export function useTopScorers(
  leagueId: string,
  season: number,
  metric: "topscorers" | "topassists",
  enabled = true
) {
  return useQuery({
    queryKey: ["league", leagueId, metric, season],
    queryFn: () => apiFetch<{ results: TopPlayer[]; total: number }>(`/api/v1/leagues/${leagueId}/${metric}?season=${season}`),
    enabled: enabled && Number.isFinite(season),
  });
}

export function useSearch(query: string) {
  return useQuery({
    queryKey: ["search", query],
    queryFn: () =>
      apiFetch<{ results: SearchHit[]; total: number }>(`/api/v1/search?q=${encodeURIComponent(query)}`),
    enabled: query.trim().length >= 2,
  });
}

// ── Analytics: scores, comparisons, predictions ──────────────────────────────

export function usePlayerRating(playerId: string, season?: number) {
  const qs = season ? `?season=${season}` : "";
  return useQuery({
    queryKey: ["player", playerId, "rating", season ?? null],
    queryFn: () => apiFetch<PlayerRating>(`/api/v1/players/${playerId}/rating${qs}`),
  });
}

export function useTeamStrength(teamId: string, season?: number) {
  const qs = season ? `?season=${season}` : "";
  return useQuery({
    queryKey: ["team", teamId, "strength", season ?? null],
    queryFn: () => apiFetch<TeamStrength>(`/api/v1/teams/${teamId}/strength${qs}`),
  });
}

export function usePlayerComparison(a?: number, b?: number, season?: number) {
  const params = new URLSearchParams();
  if (a) params.set("a", String(a));
  if (b) params.set("b", String(b));
  if (season) params.set("season", String(season));
  const qs = params.toString();
  return useQuery({
    queryKey: ["compare", "players", a ?? null, b ?? null, season ?? null],
    queryFn: () => apiFetch<PlayerComparison>(`/api/v1/players/compare?${qs}`),
    enabled: Boolean(a && b),
  });
}

export function useTeamComparison(a?: number, b?: number, season?: number) {
  const params = new URLSearchParams();
  if (a) params.set("a", String(a));
  if (b) params.set("b", String(b));
  if (season) params.set("season", String(season));
  const qs = params.toString();
  return useQuery({
    queryKey: ["compare", "teams", a ?? null, b ?? null, season ?? null],
    queryFn: () => apiFetch<TeamComparison>(`/api/v1/teams/compare?${qs}`),
    enabled: Boolean(a && b),
  });
}

export function useFixturePrediction(fixtureId: string, enabled: boolean) {
  return useQuery({
    queryKey: ["fixture", fixtureId, "prediction"],
    queryFn: () => apiFetch<FixturePrediction>(`/api/v1/fixtures/${fixtureId}/prediction`),
    enabled,
    staleTime: 10 * 60_000,
  });
}

export function useLeaguePredictions(leagueId: string, season: number, enabled = true) {
  return useQuery({
    queryKey: ["league", leagueId, "predictions", season],
    queryFn: () =>
      apiFetch<{ results: LeaguePredictionRow[]; total: number; banner: string }>(
        `/api/v1/leagues/${leagueId}/predictions?season=${season}`
      ),
    enabled: enabled && Number.isFinite(season),
  });
}

export function useLeagueModelMetrics(leagueId: string, season: number, enabled = true) {
  return useQuery({
    queryKey: ["league", leagueId, "model-metrics", season],
    queryFn: () => apiFetch<LeagueModelMetrics>(`/api/v1/leagues/${leagueId}/model-metrics?season=${season}`),
    enabled: enabled && Number.isFinite(season),
  });
}

export { LIVE_STATUSES };
