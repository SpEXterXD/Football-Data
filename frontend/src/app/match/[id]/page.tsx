"use client";

import { useParams, useSearchParams } from "next/navigation";
import Link from "next/link";
import { Suspense } from "react";

import { ShareBar } from "@/components/share-bar";
import { EmptyState, ErrorState, ListSkeleton } from "@/components/feedback";
import { PredictionCard } from "@/components/prediction-card";
import { StatusBadge } from "@/components/status-badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { UrlTabs } from "@/components/ui/tabs";
import { formatDateShort, orDash } from "@/lib/format";
import {
  useFixture,
  useFixtureEvents,
  useFixtureLineups,
  useFixturePrediction,
  useFixtureStatistics,
} from "@/lib/queries";
import type { FixtureEvent, Lineup, TeamMatchStats } from "@/lib/types";
import { cn } from "@/lib/utils";

const EVENT_ICONS: Record<string, string> = {
  Goal: "⚽",
  Card: "🟨",
  subst: "🔁",
  Var: "📺",
};

function Timeline({
  events,
  homeId,
  awayId,
  homeName,
  awayName,
}: {
  events: FixtureEvent[];
  homeId: number | null;
  awayId: number | null;
  homeName: string;
  awayName: string;
}) {
  if (events.length === 0) {
    return <EmptyState>No events recorded for this match yet.</EmptyState>;
  }
  return (
    <ol className="space-y-1.5" aria-label="Match timeline">
      {events.map((event) => {
        const isHome = event.team_id === homeId;
        const isRed = event.detail === "Red Card" || event.detail === "Yellowred Card";
        return (
          <li
            key={event.index}
            className={cn(
              "flex items-center gap-2 rounded px-2 py-1.5 text-sm odd:bg-surface-2/60",
              isHome ? "" : "flex-row-reverse text-right"
            )}
          >
            <span className="num w-9 shrink-0 text-xs font-medium text-muted" aria-hidden="true">
              {event.minute ? `${event.minute}′` : "—"}
            </span>
            <span aria-hidden="true" className="shrink-0 text-xs">
              {event.type === "Card" ? (isRed ? "🟥" : "🟨") : (EVENT_ICONS[event.type ?? ""] ?? "•")}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate">{event.player_name ?? "—"}</span>
              {event.assist_name ? (
                <span className="block truncate text-xs text-faint">
                  assist: {event.assist_name}
                </span>
              ) : null}
            </span>
            <span className="hidden shrink-0 text-xs text-faint sm:block">{event.detail ?? ""}</span>
            <span className="sr-only">
              {" — "}
              {isHome ? homeName : awayName}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

function StatRow({ label, left, right }: { label: string; left: string | null; right: string | null }) {
  return (
    <div className="grid grid-cols-[3rem_1fr_3rem] items-baseline gap-2 border-b border-line/50 py-1.5 text-sm last:border-0">
      <span className="num text-right font-medium">{left ?? "—"}</span>
      <span className="text-center text-xs uppercase tracking-wide text-faint">{label}</span>
      <span className="num font-medium">{right ?? "—"}</span>
    </div>
  );
}

function TeamStatsPanel({ stats }: { stats: TeamMatchStats[] }) {
  if (stats.length < 2) {
    return <EmptyState>Match statistics are not available for this competition.</EmptyState>;
  }
  const [home, away] = stats;
  const types = Array.from(new Set([...home.stats, ...away.stats].map((s) => s.type)));
  const valueFor = (team: TeamMatchStats, type: string) =>
    team.stats.find((s) => s.type === type)?.value ?? null;

  const possession = (team: TeamMatchStats) => {
    const raw = valueFor(team, "Ball Possession");
    if (!raw) return null;
    const parsed = Number.parseFloat(raw.replace("%", ""));
    return Number.isNaN(parsed) ? null : parsed;
  };
  const homePossession = possession(home);
  const awayPossession = possession(away);

  return (
    <div className="space-y-4">
      <ShareBar
        label="Possession"
        leftValue={homePossession}
        rightValue={awayPossession}
        leftLabel={home.team_name ?? "Home"}
        rightLabel={away.team_name ?? "Away"}
      />
      <div>
        <div className="mb-1 flex items-baseline justify-between text-sm font-medium">
          <span className="truncate">{home.team_name ?? "—"}</span>
          <span className="truncate">{away.team_name ?? "—"}</span>
        </div>
        {types.map((type) => (
          <StatRow key={type} label={type} left={valueFor(home, type)} right={valueFor(away, type)} />
        ))}
      </div>
    </div>
  );
}

function LineupColumn({ lineup }: { lineup: Lineup }) {
  return (
    <div className="min-w-0">
      <div className="mb-2 flex items-baseline justify-between gap-2">
        <span className="truncate text-sm font-semibold">{lineup.team_name ?? "—"}</span>
        <span className="num shrink-0 text-xs text-muted">{lineup.formation ?? "—"}</span>
      </div>
      <p className="mb-1 text-xs uppercase tracking-wide text-faint">Starting XI</p>
      <ul className="mb-3 space-y-0.5">
        {(lineup.starters ?? []).map((player) => (
          <li key={player.player_id} className="flex items-baseline gap-2 text-sm">
            <span className="num w-6 shrink-0 text-right text-xs text-faint">
              {orDash(player.shirt_number)}
            </span>
            <Link href={`/player/${player.player_id}`} className="min-w-0 truncate hover:text-accent">
              {player.player_name ?? "—"}
            </Link>
          </li>
        ))}
      </ul>
      <p className="mb-1 text-xs uppercase tracking-wide text-faint">Bench</p>
      <ul className="space-y-0.5">
        {(lineup.substitutes ?? []).map((player) => (
          <li key={player.player_id} className="flex items-baseline gap-2 text-sm text-muted">
            <span className="num w-6 shrink-0 text-right text-xs text-faint">
              {orDash(player.shirt_number)}
            </span>
            <Link href={`/player/${player.player_id}`} className="min-w-0 truncate hover:text-accent">
              {player.player_name ?? "—"}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

function MatchPageContent() {
  const params = useParams<{ id: string }>();
  const fixtureId = params.id;
  const searchParams = useSearchParams();
  const tab = searchParams.get("tab") ?? "timeline";

  const fixtureQuery = useFixture(fixtureId);
  const isLive = fixtureQuery.data?.is_live ?? false;
  const isUpcoming = fixtureQuery.data?.status.short === "NS";
  const eventsQuery = useFixtureEvents(fixtureId, isLive, fixtureQuery.isSuccess && tab === "timeline");
  const lineupsQuery = useFixtureLineups(fixtureId, isLive, fixtureQuery.isSuccess && tab === "lineups");
  const statsQuery = useFixtureStatistics(fixtureId, isLive, fixtureQuery.isSuccess && tab === "stats");
  const predictionQuery = useFixturePrediction(fixtureId, fixtureQuery.isSuccess && isUpcoming && tab === "prediction");

  if (fixtureQuery.isLoading) {
    return (
      <div className="space-y-3" aria-busy="true">
        <Skeleton className="h-28 w-full" />
        <ListSkeleton rows={4} />
      </div>
    );
  }
  if (fixtureQuery.isError || !fixtureQuery.data) {
    return <ErrorState message="Could not load this match." />;
  }
  const fixture = fixtureQuery.data;

  return (
    <div className="space-y-5">
      <Card>
        <CardContent className="py-4">
          <p className="mb-2 text-center text-xs text-muted">
            <Link href={`/league/${fixture.league_id}`} className="hover:text-accent">
              {orDash(fixture.round)}
            </Link>
            {" · "}
            {formatDateShort(fixture.date_utc)}
            {fixture.venue_name ? ` · ${fixture.venue_name}` : ""}
            {fixture.referee ? ` · ref: ${fixture.referee}` : ""}
          </p>
          <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-3">
            <Link
              href={`/team/${fixture.home_team.id}`}
              className="truncate text-right text-base font-semibold hover:text-accent sm:text-lg"
            >
              {fixture.home_team.name ?? "—"}
            </Link>
            <div className="flex items-center gap-2">
              <span className="num text-3xl font-bold">
                {fixture.home_goals ?? "–"}
              </span>
              <span className="num text-2xl font-semibold text-faint">:</span>
              <span className="num text-3xl font-bold">
                {fixture.away_goals ?? "–"}
              </span>
            </div>
            <Link
              href={`/team/${fixture.away_team.id}`}
              className="truncate text-base font-semibold hover:text-accent sm:text-lg"
            >
              {fixture.away_team.name ?? "—"}
            </Link>
          </div>
          <div className="mt-3 flex items-center justify-center gap-3">
            <StatusBadge status={fixture.status.short} elapsed={fixture.status.elapsed} />
            {fixture.ht_home_goals !== null && fixture.ht_away_goals !== null ? (
              <span className="num text-xs text-faint">
                HT {fixture.ht_home_goals}–{fixture.ht_away_goals}
              </span>
            ) : null}
          </div>
        </CardContent>
      </Card>

      <UrlTabs
        ariaLabel="Match sections"
        basePath={`/match/${fixtureId}`}
        items={[
          { value: "timeline", label: "Timeline" },
          { value: "stats", label: "Team stats" },
          { value: "lineups", label: "Line-ups" },
          ...(isUpcoming ? [{ value: "prediction", label: "Prediction" }] : []),
        ]}
        currentValue={tab}
      />

      {tab === "prediction" && isUpcoming ? (
        <div aria-live="polite">
          {predictionQuery.isLoading ? (
            <Card>
              <CardContent>
                <ListSkeleton rows={4} />
              </CardContent>
            </Card>
          ) : predictionQuery.isError || !predictionQuery.data ? (
            <Card>
              <CardContent>
                <EmptyState>
                  No prediction is available for this match yet. The model needs finished matches in
                  this league to calibrate.
                </EmptyState>
              </CardContent>
            </Card>
          ) : (
            <PredictionCard prediction={predictionQuery.data} />
          )}
        </div>
      ) : null}

      {tab === "timeline" ? (
        <Card>
          <CardHeader>
            <CardTitle>Timeline</CardTitle>
            {isLive ? <span className="text-xs text-warning">live, updating every 15 s</span> : null}
          </CardHeader>
          <CardContent>
            {eventsQuery.isLoading ? (
              <ListSkeleton rows={4} />
            ) : eventsQuery.isError ? (
              <ErrorState message="Could not load events." />
            ) : (
              <Timeline
                events={eventsQuery.data?.results ?? []}
                homeId={fixture.home_team.id}
                awayId={fixture.away_team.id}
                homeName={fixture.home_team.name ?? "home team"}
                awayName={fixture.away_team.name ?? "away team"}
              />
            )}
          </CardContent>
        </Card>
      ) : null}

      {tab === "stats" ? (
        <Card>
          <CardHeader>
            <CardTitle>Team statistics</CardTitle>
            {isLive ? <span className="text-xs text-warning">live</span> : null}
          </CardHeader>
          <CardContent>
            {statsQuery.isLoading ? (
              <ListSkeleton rows={5} />
            ) : statsQuery.isError ? (
              <ErrorState message="Could not load statistics." />
            ) : (
              <TeamStatsPanel stats={statsQuery.data?.results ?? []} />
            )}
          </CardContent>
        </Card>
      ) : null}

      {tab === "lineups" ? (
        <Card>
          <CardHeader>
            <CardTitle>Line-ups</CardTitle>
          </CardHeader>
          <CardContent>
            {lineupsQuery.isLoading ? (
              <ListSkeleton rows={5} />
            ) : lineupsQuery.isError ? (
              <ErrorState message="Could not load line-ups." />
            ) : (lineupsQuery.data?.results.length ?? 0) === 0 ? (
              <EmptyState>Line-ups have not been announced for this match.</EmptyState>
            ) : (
              <div className="grid gap-6 sm:grid-cols-2">
                {(lineupsQuery.data?.results ?? []).map((lineup) => (
                  <LineupColumn key={lineup.team_id} lineup={lineup} />
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}

export default function MatchPage() {
  return (
    <Suspense
      fallback={
        <div className="space-y-3" aria-busy="true">
          <Skeleton className="h-28 w-full" />
          <ListSkeleton rows={4} />
        </div>
      }
    >
      <MatchPageContent />
    </Suspense>
  );
}
