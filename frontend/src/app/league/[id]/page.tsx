"use client";

import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { FormBadges } from "@/components/form-badges";
import { EmptyState, ErrorState, ListSkeleton } from "@/components/feedback";
import { PredictionBanner } from "@/components/prediction-card";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { UrlTabs } from "@/components/ui/tabs";
import { formatDateShort, formatRating, orDash, parseSeasonParam } from "@/lib/format";
import {
  useLeague,
  useLeagueModelMetrics,
  useLeaguePredictions,
  useLeagueStandings,
  useTopScorers,
} from "@/lib/queries";

function StandingsTable({
  rows,
}: {
  rows: import("@/lib/types").StandingsRow[];
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        <caption className="sr-only">League standings with points and recent form</caption>
      <thead>
        <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-faint">
          <th scope="col" className="px-3 py-1.5 font-medium">#</th>
          <th scope="col" className="px-3 py-1.5 font-medium">Team</th>
          <th scope="col" className="px-3 py-1.5 text-right font-medium">P</th>
          <th scope="col" className="px-3 py-1.5 text-right font-medium">W</th>
          <th scope="col" className="px-3 py-1.5 text-right font-medium">D</th>
          <th scope="col" className="px-3 py-1.5 text-right font-medium">L</th>
          <th scope="col" className="px-3 py-1.5 text-right font-medium">GF</th>
          <th scope="col" className="px-3 py-1.5 text-right font-medium">GA</th>
          <th scope="col" className="px-3 py-1.5 text-right font-medium">GD</th>
          <th scope="col" className="px-3 py-1.5 text-right font-medium">Pts</th>
          <th scope="col" className="px-3 py-1.5 font-medium">Form</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr
            key={row.team_id}
            className={
              "border-b border-line/60 text-sm last:border-0 hover:bg-surface-2 " +
              (row.description ? "border-l-2 border-l-negative" : "")
            }
          >
            <td className="num px-3 py-1.5 text-muted">{row.rank}</td>
            <td className="max-w-[12rem] px-3 py-1.5">
              <Link href={`/team/${row.team_id}`} className="block truncate hover:text-accent" title={row.description ?? undefined}>
                {row.team_name}
              </Link>
            </td>
            <td className="num px-3 py-1.5 text-right">{orDash(row.played)}</td>
            <td className="num px-3 py-1.5 text-right">{orDash(row.wins)}</td>
            <td className="num px-3 py-1.5 text-right">{orDash(row.draws)}</td>
            <td className="num px-3 py-1.5 text-right">{orDash(row.losses)}</td>
            <td className="num px-3 py-1.5 text-right">{orDash(row.goals_for)}</td>
            <td className="num px-3 py-1.5 text-right">{orDash(row.goals_against)}</td>
            <td className="num px-3 py-1.5 text-right">{orDash(row.goals_diff)}</td>
            <td className="num px-3 py-1.5 text-right font-semibold">{orDash(row.points)}</td>
            <td className="px-3 py-1.5">
              <FormBadges form={row.form} />
            </td>
          </tr>
        ))}
      </tbody>
      </table>
    </div>
  );
}

function TopPlayersTable({
  rows,
  metric,
}: {
  rows: import("@/lib/types").TopPlayer[];
  metric: "goals" | "assists";
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        <caption className="sr-only">Top players by {metric}</caption>
      <thead>
        <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-faint">
          <th scope="col" className="px-3 py-1.5 font-medium">#</th>
          <th scope="col" className="px-3 py-1.5 font-medium">Player</th>
          <th scope="col" className="px-3 py-1.5 font-medium">Team</th>
          <th scope="col" className="px-3 py-1.5 text-right font-medium">Apps</th>
          <th scope="col" className="px-3 py-1.5 text-right font-medium">{metric === "goals" ? "Goals" : "Assists"}</th>
          <th scope="col" className="px-3 py-1.5 text-right font-medium">Rating</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row, index) => (
          <tr key={row.player_id} className="border-b border-line/60 text-sm last:border-0 hover:bg-surface-2">
            <td className="num px-3 py-1.5 text-muted">{index + 1}</td>
            <td className="max-w-[12rem] px-3 py-1.5">
              <Link href={`/player/${row.player_id}`} className="block truncate hover:text-accent">
                {row.player_name}
              </Link>
            </td>
            <td className="max-w-[10rem] px-3 py-1.5 text-muted">
              {row.team_id ? (
                <Link href={`/team/${row.team_id}`} className="block truncate hover:text-accent">
                  {row.team_name ?? "—"}
                </Link>
              ) : (
                "—"
              )}
            </td>
            <td className="num px-3 py-1.5 text-right">{orDash(row.appearances)}</td>
            <td className="num px-3 py-1.5 text-right font-semibold">
              {orDash(metric === "goals" ? row.goals : row.assists)}
            </td>
            <td className="num px-3 py-1.5 text-right">{formatRating(row.rating)}</td>
          </tr>
        ))}
      </tbody>
      </table>
    </div>
  );
}

function PredictedFixtureRow({
  row,
}: {
  row: import("@/lib/types").LeaguePredictionRow;
}) {
  const { fixture, prediction } = row;
  const probs = prediction.probabilities;
  return (
    <tr className="border-b border-line/60 text-sm last:border-0 hover:bg-surface-2">
      <td className="num whitespace-nowrap px-3 py-1.5 text-xs text-muted">
        {formatDateShort(fixture.date_utc)}
      </td>
      <td className="max-w-[10rem] px-3 py-1.5">
        <Link href={`/team/${fixture.home_team.id}`} className="block truncate hover:text-accent">
          {fixture.home_team.name ?? "—"}
        </Link>
      </td>
      <td className="num whitespace-nowrap px-2 py-1.5 text-center">
        <Link href={`/match/${fixture.id}`} className="font-semibold hover:text-accent">
          {prediction.predicted_score ?? "—"}
        </Link>
      </td>
      <td className="max-w-[10rem] px-3 py-1.5">
        <Link href={`/team/${fixture.away_team.id}`} className="block truncate hover:text-accent">
          {fixture.away_team.name ?? "—"}
        </Link>
      </td>
      <td className="num px-3 py-1.5 text-right text-xs text-muted">
        {probs.home === null || probs.draw === null || probs.away === null
          ? "N/A"
          : `${Math.round(probs.home * 100)}/${Math.round(probs.draw * 100)}/${Math.round(probs.away * 100)}%`}
      </td>
    </tr>
  );
}

const METRIC_LABELS: Record<string, string> = {
  accuracy: "Accuracy",
  log_loss: "Log-loss",
  brier: "Brier",
};

function TrackRecordTable({ payload }: { payload: import("@/lib/types").LeagueModelMetrics }) {
  const modelVersions = Object.keys(payload.models).sort();
  const metricNames = ["accuracy", "log_loss", "brier"];
  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        <caption className="sr-only">
          Model track record versus baseline over backfilled predictions
        </caption>
      <thead>
        <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-faint">
          <th scope="col" className="px-3 py-1.5 font-medium">Metric</th>
          {modelVersions.map((version) => (
            <th key={version} scope="col" className="px-3 py-1.5 text-right font-medium">
              {version === "baseline-frequency-v1" ? "Baseline (frequency)" : version}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {metricNames.map((metric) => (
          <tr key={metric} className="border-b border-line/60 text-sm last:border-0">
            <td className="px-3 py-1.5 text-xs uppercase tracking-wide text-faint">
              {METRIC_LABELS[metric] ?? metric}
            </td>
            {modelVersions.map((version) => {
              const entry = payload.models[version]?.[metric];
              return (
                <td key={version} className="num px-3 py-1.5 text-right font-medium">
                  {entry ? entry.value.toFixed(3) : "N/A"}
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
      </table>
    </div>
  );
}

function LeaguePageContent() {
  const router = useRouter();
  const params = useParams<{ id: string }>();
  const leagueId = params.id;
  const searchParams = useSearchParams();
  const leagueQuery = useLeague(leagueId);

  const rawSeason = parseSeasonParam(searchParams.get("season"));
  const resolvedSeason =
    rawSeason ??
    leagueQuery.data?.seasons?.find((s) => s.is_current)?.year ??
    leagueQuery.data?.seasons?.[0]?.year ??
    (leagueQuery.isFetched ? new Date().getFullYear() : Number.NaN);
  const season = Number.isFinite(resolvedSeason) ? resolvedSeason : new Date().getFullYear();

  const tab = searchParams.get("tab") ?? "table";
  const [seasonInput, setSeasonInput] = useState("");

  const seasonReady = Number.isFinite(resolvedSeason);
  const standingsQuery = useLeagueStandings(leagueId, season, seasonReady && tab === "table");
  const scorersQuery = useTopScorers(leagueId, season, "topscorers", seasonReady && tab === "topscorers");
  const assistsQuery = useTopScorers(leagueId, season, "topassists", seasonReady && tab === "topassists");
  const predictionsQuery = useLeaguePredictions(leagueId, season, seasonReady && tab === "predictions");
  const metricsQuery = useLeagueModelMetrics(leagueId, season, seasonReady && tab === "record");

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-2">
        <h1 className="text-lg font-semibold tracking-tight">
          {leagueQuery.data?.name ?? `League ${leagueId}`}
        </h1>
        {leagueQuery.data?.country_name ? (
          <span className="text-sm text-muted">{leagueQuery.data.country_name}</span>
        ) : null}
        <span className="num rounded border border-line bg-surface-2 px-2 py-0.5 text-sm text-muted">
          Season {season}
        </span>
        {leagueQuery.data?.seasons?.length ? (
          <select
            aria-label="Select season"
            value={season}
            onChange={(e) => {
              const params2 = new URLSearchParams(searchParams.toString());
              params2.set("season", e.target.value);
              router.push(`/league/${leagueId}?${params2.toString()}`);
            }}
            className="num rounded border border-line bg-surface-2 px-2 py-1 text-xs"
          >
            {leagueQuery.data.seasons.map((s) => (
              <option key={s.id} value={s.year}>
                {s.year}{s.is_current ? " (current)" : ""}
              </option>
            ))}
          </select>
        ) : (
          <form
            className="flex items-center gap-1"
            onSubmit={(event) => {
              event.preventDefault();
              const value = seasonInput.trim();
              const params2 = new URLSearchParams(searchParams.toString());
              if (value) params2.set("season", value);
              router.push(`/league/${leagueId}${params2.toString() ? `?${params2}` : ""}`);
            }}
          >
            <label htmlFor="league-season" className="sr-only">
              Season
            </label>
            <input
              id="league-season"
              type="number"
              inputMode="numeric"
              autoComplete="off"
              placeholder="Season"
              value={seasonInput}
              onChange={(event) => setSeasonInput(event.target.value)}
              className="num w-20 rounded border border-line bg-surface-2 px-2 py-1 text-xs"
            />
            <button
              type="submit"
              className="rounded border border-line bg-surface-2 px-2 py-1 text-xs hover:border-accent"
            >
              Go
            </button>
          </form>
        )}
      </div>

      <UrlTabs
        ariaLabel="League sections"
        basePath={`/league/${leagueId}`}
        extraParams={{ season: String(season) }}
        items={[
          { value: "table", label: "Table" },
          { value: "topscorers", label: "Top scorers" },
          { value: "topassists", label: "Top assists" },
          { value: "predictions", label: "Predictions" },
          { value: "record", label: "Track record" },
        ]}
        currentValue={tab}
      />

      {tab === "predictions" ? (
        <Card>
          <CardHeader>
            <CardTitle>Upcoming with predicted scores</CardTitle>
            <span className="text-xs text-faint">
              {predictionsQuery.data?.results[0]?.prediction.model_version ?? "poisson-v1"}
            </span>
          </CardHeader>
          <CardContent className="px-0 py-0">
            {predictionsQuery.isLoading ? (
              <ListSkeleton rows={5} />
            ) : predictionsQuery.isError ? (
              <ErrorState message="Could not load predictions." />
            ) : (predictionsQuery.data?.results.length ?? 0) === 0 ? (
              <div className="px-4">
                <EmptyState>
                  No stored predictions yet. The worker generates them for upcoming fixtures.
                </EmptyState>
              </div>
            ) : (
              <>
                <div className="overflow-x-auto">
                  <table className="w-full">
                    <caption className="sr-only">Upcoming fixtures with model-predicted scores</caption>
                    <thead>
                      <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-faint">
                        <th scope="col" className="px-3 py-1.5 font-medium">Kick-off</th>
                        <th scope="col" className="px-3 py-1.5 font-medium">Home</th>
                        <th scope="col" className="px-2 py-1.5 text-center font-medium">Predicted</th>
                        <th scope="col" className="px-3 py-1.5 font-medium">Away</th>
                        <th scope="col" className="px-3 py-1.5 text-right font-medium">H/D/A</th>
                      </tr>
                    </thead>
                    <tbody>
                      {predictionsQuery.data!.results.map((row) => (
                        <PredictedFixtureRow key={row.fixture.id} row={row} />
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="px-4 pb-4 pt-3">
                  <PredictionBanner text={predictionsQuery.data!.banner} />
                </div>
              </>
            )}
          </CardContent>
        </Card>
      ) : null}

      {tab === "record" ? (
        <Card>
          <CardHeader>
            <CardTitle>Model track record</CardTitle>
            <span className="text-xs text-faint">
              scored on backfilled predictions only · {metricsQuery.data?.total ?? 0} samples
            </span>
          </CardHeader>
          <CardContent className="space-y-3">
            {metricsQuery.isLoading ? (
              <ListSkeleton rows={3} />
            ) : metricsQuery.isError ? (
              <ErrorState message="Could not load the track record." />
            ) : !metricsQuery.data || Object.keys(metricsQuery.data.models).length === 0 ? (
              <EmptyState>
                No scored predictions yet. Metrics appear once finished matches allow scoring.
              </EmptyState>
            ) : (
              <>
                <TrackRecordTable payload={metricsQuery.data} />
                {metricsQuery.data.low_sample ? (
                  <p className="text-xs text-warning" role="note">
                    {metricsQuery.data.note ?? "Sample is small; treat these numbers as indicative."}
                  </p>
                ) : null}
                <PredictionBanner text={metricsQuery.data.banner} />
              </>
            )}
          </CardContent>
        </Card>
      ) : null}

      {tab === "table" ? (
        <Card>
          <CardHeader>
            <CardTitle>Standings</CardTitle>
            <span className="text-xs text-faint">red edge marks relegation places</span>
          </CardHeader>
          <CardContent className="px-0 py-0">
            {standingsQuery.isLoading ? (
              <ListSkeleton rows={6} />
            ) : standingsQuery.isError ? (
              <ErrorState message="Could not load standings." />
            ) : (standingsQuery.data?.results.length ?? 0) === 0 ? (
              <div className="px-4">
                <EmptyState>No standings available for this season.</EmptyState>
              </div>
            ) : (
              <StandingsTable rows={standingsQuery.data!.results} />
            )}
          </CardContent>
        </Card>
      ) : null}

      {tab === "topscorers" ? (
        <Card>
          <CardHeader>
            <CardTitle>Top scorers</CardTitle>
          </CardHeader>
          <CardContent className="px-0 py-0">
            {scorersQuery.isLoading ? (
              <ListSkeleton rows={4} />
            ) : scorersQuery.isError ? (
              <ErrorState message="Could not load top scorers." />
            ) : (scorersQuery.data?.results.length ?? 0) === 0 ? (
              <div className="px-4">
                <EmptyState>No goals recorded yet this season.</EmptyState>
              </div>
            ) : (
              <TopPlayersTable rows={scorersQuery.data!.results} metric="goals" />
            )}
          </CardContent>
        </Card>
      ) : null}

      {tab === "topassists" ? (
        <Card>
          <CardHeader>
            <CardTitle>Top assists</CardTitle>
          </CardHeader>
          <CardContent className="px-0 py-0">
            {assistsQuery.isLoading ? (
              <ListSkeleton rows={4} />
            ) : assistsQuery.isError ? (
              <ErrorState message="Could not load top assists." />
            ) : (assistsQuery.data?.results.length ?? 0) === 0 ? (
              <div className="px-4">
                <EmptyState>No assists recorded yet this season.</EmptyState>
              </div>
            ) : (
              <TopPlayersTable rows={assistsQuery.data!.results} metric="assists" />
            )}
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}

export default function LeaguePage() {
  return (
    <Suspense
      fallback={
        <div className="space-y-3" aria-busy="true">
          <Skeleton className="h-10 w-64" />
          <ListSkeleton rows={6} />
        </div>
      }
    >
      <LeaguePageContent />
    </Suspense>
  );
}
