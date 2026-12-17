"use client";

import Link from "next/link";

import { EmptyState, ErrorState, ListSkeleton } from "@/components/feedback";
import { FixtureTable } from "@/components/fixture-table";
import { InsightCard } from "@/components/insight-card";
import { ConfidenceBadge } from "@/components/score-meter";
import { PredictionBanner } from "@/components/prediction-card";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useDashboard } from "@/lib/queries";

function TrendColumn({
  title,
  rows,
}: {
  title: string;
  rows: { team_id: number; team_name: string; recent_ppg: number; previous_ppg: number; delta: number }[];
}) {
  if (rows.length === 0) {
    return (
      <div>
        <p className="mb-1 text-xs uppercase tracking-wide text-faint">{title}</p>
        <EmptyState>Not enough finished matches yet.</EmptyState>
      </div>
    );
  }
  return (
    <div>
      <p className="mb-1 text-xs uppercase tracking-wide text-faint">{title}</p>
      <ul className="space-y-1">
        {rows.map((row) => (
          <li key={row.team_id}>
            <Link
              href={`/team/${row.team_id}`}
              className="flex items-baseline justify-between gap-2 rounded px-2 py-1.5 text-sm hover:bg-surface-2"
            >
              <span className="truncate">{row.team_name}</span>
              <span className="num shrink-0 text-xs text-muted">
                {row.previous_ppg} → {row.recent_ppg} PPG
                <span
                  className={
                    "ml-1.5 font-semibold " + (row.delta > 0 ? "text-positive" : "text-negative")
                  }
                >
                  {row.delta > 0 ? "+" : ""}
                  {row.delta}
                </span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function DashboardPage() {
  const query = useDashboard();
  const data = query.data;

  return (
    <div className="space-y-6">
      <section aria-label="Page introduction" className="flex flex-wrap items-baseline justify-between gap-2">
        <h1 className="text-lg font-semibold tracking-tight">Match day dashboard</h1>
        <div className="flex items-center gap-3 text-xs">
          {data?.league_id ? (
            <Link
              href={
                data.season
                  ? `/league/${data.league_id}?season=${data.season}`
                  : `/league/${data.league_id}`
              }
              className="text-accent hover:underline"
            >
              League table &amp; track record →
            </Link>
          ) : null}
          <span className="text-faint">All times shown in your local timezone.</span>
        </div>
      </section>

      <section aria-label="Live matches" aria-live="polite">
        <Card>
          <CardHeader>
            <CardTitle>Live now</CardTitle>
            <span className="text-xs text-faint">
              {(data?.live.total ?? 0) > 0 ? "updates every 30 s" : "polls while live"}
            </span>
          </CardHeader>
          <CardContent className="px-0 py-0">
            {query.isLoading ? (
              <div className="px-4">
                <ListSkeleton rows={2} />
              </div>
            ) : query.isError ? (
              <div className="px-4">
                <ErrorState />
              </div>
            ) : (data?.live.results.length ?? 0) === 0 ? (
              <div className="px-4">
                <EmptyState>No live matches right now.</EmptyState>
              </div>
            ) : (
              <FixtureTable
                fixtures={data!.live.results}
                caption="Currently playing matches"
              />
            )}
          </CardContent>
        </Card>
      </section>

      {data?.model_pick ? (
        <section aria-label="Model pick of the round">
          <Card>
            <CardHeader>
              <CardTitle>Model pick of the round</CardTitle>
              <span className="text-xs text-faint">
                highest-confidence stored prediction · {data.model_pick.model_version}
              </span>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-3">
                <Link
                  href={`/team/${data.model_pick.fixture.home_team.id}`}
                  className="truncate text-right text-sm font-semibold hover:text-accent"
                >
                  {data.model_pick.fixture.home_team.name ?? "—"}
                </Link>
                <Link href={`/match/${data.model_pick.fixture.id}`} className="text-center">
                  <span className="num block text-2xl font-bold hover:text-accent">
                    {data.model_pick.predicted_score ?? "—"}
                  </span>
                  <span className="text-xs text-faint">predicted</span>
                </Link>
                <Link
                  href={`/team/${data.model_pick.fixture.away_team.id}`}
                  className="truncate text-sm font-semibold hover:text-accent"
                >
                  {data.model_pick.fixture.away_team.name ?? "—"}
                </Link>
              </div>
              <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1 text-sm">
                <span className="num">
                  H {data.model_pick.probabilities.home === null ? "N/A" : `${Math.round(data.model_pick.probabilities.home * 100)}%`}
                </span>
                <span className="num">
                  D {data.model_pick.probabilities.draw === null ? "N/A" : `${Math.round(data.model_pick.probabilities.draw * 100)}%`}
                </span>
                <span className="num">
                  A {data.model_pick.probabilities.away === null ? "N/A" : `${Math.round(data.model_pick.probabilities.away * 100)}%`}
                </span>
                <ConfidenceBadge confidence={data.model_pick.confidence} />
              </div>
              <PredictionBanner text={data.model_pick.banner} />
            </CardContent>
          </Card>
        </section>
      ) : null}

      {data?.insights && data.insights.results.length > 0 ? (
        <section aria-label="System insights">
          <Card>
            <CardHeader>
              <CardTitle>Insights</CardTitle>
              <span className="text-xs text-faint">rule-based, from current data</span>
            </CardHeader>
            <CardContent className="grid gap-2 md:grid-cols-2">
              {data.insights.results.map((insight) => (
                <InsightCard key={`${insight.code}-${insight.entity_id}`} insight={insight} />
              ))}
            </CardContent>
          </Card>
        </section>
      ) : null}

      {data?.trending ? (
        <section aria-label="Trending teams">
          <Card>
            <CardHeader>
              <CardTitle>Trending</CardTitle>
              <span className="text-xs text-faint">
                points per game, last {data.trending.window} matches vs previous {data.trending.window}
              </span>
            </CardHeader>
            <CardContent className="grid gap-4 md:grid-cols-2">
              <TrendColumn title="Rising" rows={data.trending.rising} />
              <TrendColumn title="Falling" rows={data.trending.falling} />
            </CardContent>
          </Card>
        </section>
      ) : null}

      <section aria-label="Upcoming fixtures">
        <Card>
          <CardHeader>
            <CardTitle>Upcoming</CardTitle>
          </CardHeader>
          <CardContent className="px-0 py-0">
            {query.isLoading ? (
              <div className="px-4">
                <ListSkeleton rows={3} />
              </div>
            ) : (data?.upcoming.results.length ?? 0) === 0 ? (
              <div className="px-4">
                <EmptyState>No upcoming matches scheduled in the current data.</EmptyState>
              </div>
            ) : (
              <FixtureTable fixtures={data!.upcoming.results} withDate caption="Upcoming fixtures" />
            )}
          </CardContent>
        </Card>
      </section>

      <section aria-label="Recent results">
        <Card>
          <CardHeader>
            <CardTitle>Recent results</CardTitle>
          </CardHeader>
          <CardContent className="px-0 py-0">
            {query.isLoading ? (
              <div className="px-4">
                <ListSkeleton rows={3} />
              </div>
            ) : (data?.recent.results.length ?? 0) === 0 ? (
              <div className="px-4">
                <EmptyState>No finished matches yet.</EmptyState>
              </div>
            ) : (
              <FixtureTable fixtures={data!.recent.results} withDate caption="Recent results" />
            )}
          </CardContent>
        </Card>
      </section>
    </div>
  );
}
