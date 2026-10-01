"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { FormBadges } from "@/components/form-badges";
import { EmptyState, ErrorState, ListSkeleton } from "@/components/feedback";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { UrlTabs } from "@/components/ui/tabs";
import { formatRating, orDash } from "@/lib/format";
import { useLeagueStandings, useTopScorers } from "@/lib/queries";

function StandingsTable({
  rows,
}: {
  rows: import("@/lib/types").StandingsRow[];
}) {
  return (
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
  );
}

function LeaguePageContent() {
  const params = useParams<{ id: string }>();
  const leagueId = params.id;
  const searchParams = useSearchParams();
  const season = Number(searchParams.get("season") ?? new Date().getFullYear());
  const tab = searchParams.get("tab") ?? "table";
  const [seasonInput, setSeasonInput] = useState("");

  const standingsQuery = useLeagueStandings(leagueId, season);
  const scorersQuery = useTopScorers(leagueId, season, "topscorers");
  const assistsQuery = useTopScorers(leagueId, season, "topassists");

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-2">
        <h1 className="text-lg font-semibold tracking-tight">League {leagueId}</h1>
        <span className="num rounded border border-line bg-surface-2 px-2 py-0.5 text-sm text-muted">
          Season {season}
        </span>
        <form
          className="flex items-center gap-1"
          onSubmit={(event) => {
            event.preventDefault();
            const value = seasonInput.trim();
            const params2 = new URLSearchParams(searchParams.toString());
            if (value) params2.set("season", value);
            window.location.href = `/league/${leagueId}${params2.toString() ? `?${params2}` : ""}`;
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
      </div>

      <UrlTabs
        ariaLabel="League sections"
        basePath={`/league/${leagueId}`}
        extraParams={{ season: String(season) }}
        items={[
          { value: "table", label: "Table" },
          { value: "topscorers", label: "Top scorers" },
          { value: "topassists", label: "Top assists" },
        ]}
        currentValue={tab}
      />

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
