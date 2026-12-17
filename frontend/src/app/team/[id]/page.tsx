"use client";

import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { CompareWith } from "@/components/compare-with";
import { EmptyState, ErrorState, ListSkeleton } from "@/components/feedback";
import { FixtureTable } from "@/components/fixture-table";
import { FormBadges } from "@/components/form-badges";
import { ConfidenceBadge, ScoreDial, ScoreMeter } from "@/components/score-meter";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { formatNumber, orDash, parseSeasonParam } from "@/lib/format";
import { useTeamOverview, useTeamStrength } from "@/lib/queries";

function SeasonStat({ label, value }: { label: string; value: string | number | null }) {
  return (
    <div className="min-w-0">
      <p className="num truncate text-lg font-semibold">{orDash(value)}</p>
      <p className="text-xs uppercase tracking-wide text-faint">{label}</p>
    </div>
  );
}

function TeamPageContent() {
  const router = useRouter();
  const params = useParams<{ id: string }>();
  const teamId = params.id;
  const [seasonInput, setSeasonInput] = useState("");
  const seasonParam = useSearchParams().get("season");
  const season = parseSeasonParam(seasonParam);

  const query = useTeamOverview(teamId, season);
  const strengthQuery = useTeamStrength(teamId, season);

  if (query.isLoading) {
    return (
      <div className="space-y-3" aria-busy="true">
        <Skeleton className="h-24 w-full" />
        <ListSkeleton rows={5} />
      </div>
    );
  }
  if (query.isError || !query.data) {
    return <ErrorState message="Could not load this team." />;
  }
  const { team, standings, season_statistics, form, recent_fixtures, upcoming_fixtures, squad } =
    query.data;

  return (
    <div className="space-y-5">
      <Card>
        <CardContent className="py-4">
          <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <h1 className="text-lg font-semibold tracking-tight">{team.name}</h1>
            {team.code ? <span className="text-sm text-muted">{team.code}</span> : null}
            <span className="text-sm text-muted">
              {[team.country, team.founded ? `est. ${team.founded}` : null].filter(Boolean).join(" · ")}
            </span>
            {standings ? (
              <span className="num ml-auto rounded border border-line bg-surface-2 px-2 py-0.5 text-sm">
                Rank {standings.rank} · {orDash(standings.points, " pts")}
              </span>
            ) : null}
            <CompareWith kind="team" subjectId={teamId} season={season} />
          </div>
          {team.venue ? (
            <p className="mt-1 text-sm text-muted">
              {team.venue.name}
              {team.venue.city ? `, ${team.venue.city}` : ""}
              {team.venue.capacity ? ` · ${formatNumber(team.venue.capacity)} seats` : ""}
            </p>
          ) : null}
        </CardContent>
      </Card>

      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Season</CardTitle>
            <form
              className="flex items-center gap-1"
              onSubmit={(event) => {
                event.preventDefault();
                const value = seasonInput.trim();
                router.push(value
                  ? `/team/${teamId}?season=${encodeURIComponent(value)}`
                  : `/team/${teamId}`);
              }}
            >
              <label htmlFor="team-season" className="sr-only">
                Season
              </label>
              <input
                id="team-season"
                type="number"
                inputMode="numeric"
                autoComplete="off"
                placeholder={season ? String(season) : "Season"}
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
          </CardHeader>
          <CardContent>
            {season_statistics ? (
              <div className="grid grid-cols-4 gap-2">
                <SeasonStat label="P" value={season_statistics.played} />
                <SeasonStat label="W" value={season_statistics.wins} />
                <SeasonStat label="D" value={season_statistics.draws} />
                <SeasonStat label="L" value={season_statistics.losses} />
                <SeasonStat label="GF" value={season_statistics.goals_for} />
                <SeasonStat label="GA" value={season_statistics.goals_against} />
                <SeasonStat label="GD" value={season_statistics.goals_for !== null && season_statistics.goals_against !== null ? season_statistics.goals_for - season_statistics.goals_against : null} />
                <SeasonStat label="PPG" value={form.season?.ppg ?? null} />
              </div>
            ) : (
              <EmptyState>No season aggregates available for this team.</EmptyState>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Form</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            <div className="flex items-center gap-2">
              <FormBadges form={form.last5.form} />
              <span className="num text-sm text-muted">
                {orDash(form.last5.ppg)} PPG last {form.last5.played || 5}
              </span>
            </div>
            {form.season ? (
              <div className="grid grid-cols-2 gap-2 text-sm">
                <div className="rounded border border-line bg-surface-2 px-2 py-1.5">
                  <p className="text-xs text-faint">Home PPG</p>
                  <p className="num font-semibold">{orDash(form.season.home_ppg)}</p>
                </div>
                <div className="rounded border border-line bg-surface-2 px-2 py-1.5">
                  <p className="text-xs text-faint">Away PPG</p>
                  <p className="num font-semibold">{orDash(form.season.away_ppg)}</p>
                </div>
              </div>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Goals</CardTitle>
          </CardHeader>
          <CardContent>
            {season_statistics ? (
              <div className="grid grid-cols-2 gap-2 text-sm">
                <div className="rounded border border-line bg-surface-2 px-2 py-1.5">
                  <p className="text-xs text-faint">Scored / conceded</p>
                  <p className="num font-semibold">
                    {orDash(season_statistics.goals_for)} : {orDash(season_statistics.goals_against)}
                  </p>
                </div>
                <div className="rounded border border-line bg-surface-2 px-2 py-1.5">
                  <p className="text-xs text-faint">Home / away scored</p>
                  <p className="num font-semibold">
                    {orDash(season_statistics.home_goals_for)} : {orDash(season_statistics.away_goals_for)}
                  </p>
                </div>
              </div>
            ) : (
              <EmptyState>No goal data available.</EmptyState>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Strength profile</CardTitle>
          <span className="text-xs text-faint">
            {strengthQuery.data?.weights_version ?? "team-score-v2"} · league-normalized
          </span>
        </CardHeader>
        <CardContent>
          {strengthQuery.isLoading ? (
            <ListSkeleton rows={3} />
          ) : strengthQuery.isError ? (
            <ErrorState message="Could not load the strength profile." />
          ) : !strengthQuery.data || strengthQuery.data.overall === null ? (
            <EmptyState>{strengthQuery.data?.note ?? "Not enough data to compute strength yet."}</EmptyState>
          ) : (
            <div className="grid gap-4 sm:grid-cols-[10rem_1fr_auto] sm:items-center">
              <ScoreDial score={strengthQuery.data.overall} label="Overall" />
              <div className="space-y-2.5">
                {Object.entries(strengthQuery.data.components).map(([key, component]) => (
                  <ScoreMeter key={key} label={key} component={component} />
                ))}
              </div>
              <div className="space-y-2 sm:w-44">
                <ConfidenceBadge
                  confidence={
                    (strengthQuery.data.sample?.played ?? 0) >= 6
                      ? "high"
                      : (strengthQuery.data.sample?.played ?? 0) >= 3
                        ? "medium"
                        : "low"
                  }
                />
                <p className="text-xs text-muted">
                  vs {orDash(strengthQuery.data.sample?.played)} finished matches; league averages are
                  computed from {orDash(strengthQuery.data.sample?.league_teams_sampled)} teams.
                </p>
                <p className="text-xs text-faint">
                  50 = league average, 100 = roughly twice the league-average rate.
                </p>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Recent matches</CardTitle>
          </CardHeader>
          <CardContent className="px-0 py-0">
            {recent_fixtures.length === 0 ? (
              <div className="px-4">
                <EmptyState>No finished matches yet.</EmptyState>
              </div>
            ) : (
              <FixtureTable fixtures={recent_fixtures} withDate caption="Recent finished matches" />
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Upcoming</CardTitle>
          </CardHeader>
          <CardContent className="px-0 py-0">
            {upcoming_fixtures.length === 0 ? (
              <div className="px-4">
                <EmptyState>No upcoming matches scheduled.</EmptyState>
              </div>
            ) : (
              <FixtureTable fixtures={upcoming_fixtures} withDate caption="Upcoming matches" />
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Squad</CardTitle>
          <span className="text-xs text-faint">{squad.length} players with season data</span>
        </CardHeader>
        <CardContent className="px-0 py-0">
          {squad.length === 0 ? (
            <div className="px-4">
              <EmptyState>No player statistics available for this team.</EmptyState>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full">
                <caption className="sr-only">Squad players with season statistics</caption>
              <thead>
                <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-faint">
                  <th scope="col" className="px-3 py-1.5 font-medium">Player</th>
                  <th scope="col" className="px-3 py-1.5 font-medium">Pos</th>
                  <th scope="col" className="px-3 py-1.5 text-right font-medium">Apps</th>
                  <th scope="col" className="px-3 py-1.5 text-right font-medium">Goals</th>
                  <th scope="col" className="px-3 py-1.5 text-right font-medium">Assists</th>
                  <th scope="col" className="px-3 py-1.5 text-right font-medium">Rating</th>
                </tr>
              </thead>
              <tbody>
                {squad.map((player) => (
                  <tr key={player.id} className="border-b border-line/60 last:border-0 hover:bg-surface-2">
                    <td className="max-w-[14rem] px-3 py-1.5 text-sm">
                      <Link href={`/player/${player.id}`} className="block truncate hover:text-accent">
                        {player.name ?? "—"}
                      </Link>
                    </td>
                    <td className="px-3 py-1.5 text-sm text-muted">{orDash(player.position)}</td>
                    <td className="num px-3 py-1.5 text-right text-sm">{orDash(player.appearances)}</td>
                    <td className="num px-3 py-1.5 text-right text-sm">{orDash(player.goals)}</td>
                    <td className="num px-3 py-1.5 text-right text-sm">{orDash(player.assists)}</td>
                    <td className="num px-3 py-1.5 text-right text-sm">{orDash(player.rating)}</td>
                  </tr>
                ))}
              </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

export default function TeamPage() {
  return (
    <Suspense
      fallback={
        <div className="space-y-3" aria-busy="true">
          <Skeleton className="h-24 w-full" />
          <ListSkeleton rows={5} />
        </div>
      }
    >
      <TeamPageContent />
    </Suspense>
  );
}
