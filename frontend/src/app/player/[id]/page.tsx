"use client";

import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { CompareWith } from "@/components/compare-with";
import { EmptyState, ErrorState, ListSkeleton } from "@/components/feedback";
import { ConfidenceBadge, ScoreDial, ScoreMeter } from "@/components/score-meter";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { UrlTabs } from "@/components/ui/tabs";
import { formatDateShort, formatRating, orDash, parseSeasonParam } from "@/lib/format";
import { usePlayerOverview, usePlayerRating } from "@/lib/queries";

function Metric({ label, value }: { label: string; value: string | number | null | undefined }) {
  return (
    <div className="min-w-0 rounded border border-line bg-surface-2 px-2.5 py-2">
      <p className="num truncate text-base font-semibold">{orDash(value ?? null)}</p>
      <p className="text-xs uppercase tracking-wide text-faint">{label}</p>
    </div>
  );
}

function RatingPill({ rating }: { rating: number | null }) {
  if (rating === null) {
    return <span className="num text-sm text-faint">—</span>;
  }
  const tone =
    rating >= 7.5 ? "text-positive" : rating >= 6.5 ? "text-foreground" : "text-negative";
  return <span className={`num text-sm font-semibold ${tone}`}>{formatRating(rating)}</span>;
}

function PlayerPageContent() {
  const router = useRouter();
  const params = useParams<{ id: string }>();
  const playerId = params.id;
  const searchParams = useSearchParams();
  const seasonParam = searchParams.get("season");
  const season = parseSeasonParam(seasonParam);
  const tab = searchParams.get("tab") ?? "form";
  const [seasonInput, setSeasonInput] = useState("");

  const query = usePlayerOverview(playerId, season);
  const ratingQuery = usePlayerRating(playerId, season);

  if (query.isLoading) {
    return (
      <div className="space-y-3" aria-busy="true">
        <Skeleton className="h-24 w-full" />
        <ListSkeleton rows={5} />
      </div>
    );
  }
  if (query.isError || !query.data) {
    return <ErrorState message="Could not load this player." />;
  }
  const { player, season_statistics: stats, form } = query.data;

  return (
    <div className="space-y-5">
      <Card>
        <CardContent className="py-4">
          <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <h1 className="text-lg font-semibold tracking-tight">{player.name}</h1>
            {stats?.position ? (
              <span className="rounded border border-line bg-surface-2 px-1.5 py-0.5 text-xs font-medium text-muted">
                {stats.position}
              </span>
            ) : null}
            <span className="text-sm text-muted">
              {[player.nationality, player.age ? `${player.age} y/o` : null, player.height, player.weight]
                .filter(Boolean)
                .join(" · ")}
            </span>
            {stats?.team_id ? (
              <Link
                href={`/team/${stats.team_id}`}
                className="ml-auto text-sm text-accent hover:underline"
              >
                Team profile →
              </Link>
            ) : null}
            <CompareWith kind="player" subjectId={playerId} season={season} />
          </div>
        </CardContent>
      </Card>

      {stats ? (
        <Card>
          <CardHeader>
            <CardTitle>Season {stats.season}</CardTitle>
            <form
              className="flex items-center gap-1"
              onSubmit={(event) => {
                event.preventDefault();
                const value = seasonInput.trim();
                router.push(value
                  ? `/player/${playerId}?season=${encodeURIComponent(value)}`
                  : `/player/${playerId}`);
              }}
            >
              <label htmlFor="player-season" className="sr-only">
                Season
              </label>
              <input
                id="player-season"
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
            <div className="grid grid-cols-3 gap-2 sm:grid-cols-6">
              <Metric label="Apps" value={stats.appearances} />
              <Metric label="Minutes" value={stats.minutes} />
              <Metric label="Goals" value={stats.goals} />
              <Metric label="Assists" value={stats.assists} />
              <Metric label="Shots" value={stats.shots_total} />
              <Metric label="Avg rating" value={formatRating(stats.rating)} />
            </div>
          </CardContent>
        </Card>
      ) : (
        <Card>
          <CardContent>
            <EmptyState>No season statistics available for this player.</EmptyState>
          </CardContent>
        </Card>
      )}

      <UrlTabs
        ariaLabel="Player sections"
        basePath={`/player/${playerId}`}
        extraParams={season ? { season: String(season) } : { season: undefined }}
        items={[
          { value: "form", label: "Form" },
          { value: "rating", label: "Rating" },
          { value: "log", label: "Match log" },
        ]}
        currentValue={tab}
      />

      {tab === "form" ? (
        <Card>
          <CardHeader>
            <CardTitle>Rolling form</CardTitle>
            <span className="text-xs text-faint">
              based on {form.matches_available} finished {form.matches_available === 1 ? "match" : "matches"}
            </span>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-3 gap-2 sm:grid-cols-4">
              {Object.entries(form.windows).map(([window, value]) => (
                <Metric key={window} label={`Last ${window}`} value={value ?? "—"} />
              ))}
              <Metric label="Season avg" value={form.season_avg_rating ?? "—"} />
            </div>
            {form.trend ? (
              <div className="flex items-center gap-2 text-sm">
                <span className="text-xs uppercase tracking-wide text-faint">Trend</span>
                <span
                  className={
                    "rounded-sm border px-1.5 py-0.5 text-xs font-medium " +
                    (form.trend === "rising"
                      ? "border-positive/30 bg-positive/10 text-positive"
                      : form.trend === "falling"
                        ? "border-negative/30 bg-negative/10 text-negative"
                        : "border-line bg-surface-2 text-muted")
                  }
                >
                  {form.trend}
                </span>
              </div>
            ) : (
              <EmptyState>
                Not enough rated matches to compute a trend yet (needs at least 3).
              </EmptyState>
            )}
          </CardContent>
        </Card>
      ) : null}

      {tab === "rating" ? (
        <Card>
          <CardHeader>
            <CardTitle>Composite rating</CardTitle>
            <span className="text-xs text-faint">
              {ratingQuery.data?.weights_version ?? "player-score-v1"}
              {ratingQuery.data?.position_profile ? ` · ${ratingQuery.data.position_profile} profile` : ""}
            </span>
          </CardHeader>
          <CardContent>
            {ratingQuery.isLoading ? (
              <ListSkeleton rows={4} />
            ) : ratingQuery.isError ? (
              <ErrorState message="Could not load the rating." />
            ) : !ratingQuery.data || ratingQuery.data.overall === null ? (
              <EmptyState>{ratingQuery.data?.note ?? "Not enough data to compute a rating yet."}</EmptyState>
            ) : (
              <div className="space-y-4">
                <div className="grid gap-2 sm:grid-cols-[10rem_1fr_auto] sm:items-center">
                  <ScoreDial score={ratingQuery.data.overall} label="Overall" />
                  <div className="space-y-2.5">
                    {Object.entries(ratingQuery.data.components).map(([key, component]) => (
                      <ScoreMeter key={key} label={key} component={component} />
                    ))}
                  </div>
                  <div className="space-y-2 sm:w-40">
                    <ConfidenceBadge confidence={ratingQuery.data.confidence} />
                    <dl className="text-xs text-muted">
                      <div className="flex justify-between gap-2">
                        <dt>Appearances</dt>
                        <dd className="num">{orDash(ratingQuery.data.sample?.appearances)}</dd>
                      </div>
                      <div className="flex justify-between gap-2">
                        <dt>Minutes</dt>
                        <dd className="num">{orDash(ratingQuery.data.sample?.minutes)}</dd>
                      </div>
                      <div className="flex justify-between gap-2">
                        <dt>Rated matches</dt>
                        <dd className="num">{orDash(ratingQuery.data.sample?.rated_matches)}</dd>
                      </div>
                    </dl>
                    <p className="text-xs text-faint">
                      N/A components are excluded from the weighted mean; missing data is never invented.
                    </p>
                  </div>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      ) : null}

      {tab === "log" ? (
        <Card>
          <CardHeader>
            <CardTitle>Match log</CardTitle>
          </CardHeader>
          <CardContent className="px-0 py-0">
            {form.recent_matches.length === 0 ? (
              <div className="px-4">
                <EmptyState>No finished matches with player data.</EmptyState>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full">
                  <caption className="sr-only">Recent matches with player performance</caption>
                <thead>
                  <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-faint">
                    <th scope="col" className="px-3 py-1.5 font-medium">Date</th>
                    <th scope="col" className="px-3 py-1.5 font-medium">Match</th>
                    <th scope="col" className="px-2 py-1.5 text-center font-medium">Score</th>
                    <th scope="col" className="px-3 py-1.5 text-right font-medium">Min</th>
                    <th scope="col" className="px-3 py-1.5 text-right font-medium">G</th>
                    <th scope="col" className="px-3 py-1.5 text-right font-medium">A</th>
                    <th scope="col" className="px-3 py-1.5 text-right font-medium">Rating</th>
                  </tr>
                </thead>
                <tbody>
                  {form.recent_matches.map((row) => (
                    <tr key={row.fixture_id} className="border-b border-line/60 last:border-0 hover:bg-surface-2">
                      <td className="num whitespace-nowrap px-3 py-1.5 text-xs text-muted">
                        {formatDateShort(row.date_utc)}
                      </td>
                      <td className="px-3 py-1.5 text-sm">
                        <Link href={`/match/${row.fixture_id}`} className="block max-w-[15rem] truncate hover:text-accent">
                          {row.home_team_name ?? "—"} vs {row.away_team_name ?? "—"}
                        </Link>
                      </td>
                      <td className="num whitespace-nowrap px-2 py-1.5 text-center text-sm">
                        {row.home_goals !== null && row.away_goals !== null
                          ? `${row.home_goals}–${row.away_goals}`
                          : "—"}
                      </td>
                      <td className="num px-3 py-1.5 text-right text-sm">{orDash(row.minutes)}</td>
                      <td className="num px-3 py-1.5 text-right text-sm">{orDash(row.goals)}</td>
                      <td className="num px-3 py-1.5 text-right text-sm">{orDash(row.assists)}</td>
                      <td className="px-3 py-1.5 text-right">
                        <RatingPill rating={row.rating} />
                      </td>
                    </tr>
                  ))}
                </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}

export default function PlayerPage() {
  return (
    <Suspense
      fallback={
        <div className="space-y-3" aria-busy="true">
          <Skeleton className="h-24 w-full" />
          <ListSkeleton rows={5} />
        </div>
      }
    >
      <PlayerPageContent />
    </Suspense>
  );
}
