"use client";

import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";

import { EntityPicker } from "@/components/entity-picker";
import { EmptyState, ErrorState, ListSkeleton } from "@/components/feedback";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { orDash } from "@/lib/format";
import { usePlayerComparison } from "@/lib/queries";
import type { ComparisonSubject } from "@/lib/types";

const METRIC_LABELS: Record<string, string> = {
  rating: "Average rating",
  goals_per_90: "Goals per 90",
  assists_per_90: "Assists per 90",
  shots_on_target_pct: "Shots on target %",
  key_passes_per_90: "Key passes per 90",
  dribbles_success_pct: "Dribble success %",
  tackles_interceptions_per_90: "Tackles + interceptions / 90",
  duels_won_pct: "Duels won %",
};

function MetricTable({ a, b }: { a: ComparisonSubject; b: ComparisonSubject }) {
  const keys = Array.from(new Set([...Object.keys(a.metrics), ...Object.keys(b.metrics)])).filter(
    (key) => a.metrics[key] !== null || b.metrics[key] !== null
  );
  return (
    <table className="w-full">
      <caption className="sr-only">Per-90 metric comparison</caption>
      <thead>
        <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-faint">
          <th scope="col" className="px-3 py-1.5 text-right font-medium">{a.name}</th>
          <th scope="col" className="px-3 py-1.5 text-center font-medium">Metric</th>
          <th scope="col" className="px-3 py-1.5 font-medium">{b.name}</th>
        </tr>
      </thead>
      <tbody>
        {keys.map((key) => (
          <tr key={key} className="border-b border-line/60 last:border-0">
            <td className="num px-3 py-1.5 text-right text-sm font-medium">{orDash(a.metrics[key])}</td>
            <td className="px-3 py-1.5 text-center text-xs uppercase tracking-wide text-faint">
              {METRIC_LABELS[key] ?? key}
            </td>
            <td className="num px-3 py-1.5 text-sm font-medium">{orDash(b.metrics[key])}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function ComparePlayersContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const [seasonInput, setSeasonInput] = useState("");
  const a = searchParams.get("a") ? Number(searchParams.get("a")) : undefined;
  const b = searchParams.get("b") ? Number(searchParams.get("b")) : undefined;
  const seasonParam = searchParams.get("season");
  const season = seasonParam ? Number(seasonParam) : undefined;

  const query = usePlayerComparison(a, b, season);

  const navigate = (nextA?: number, nextB?: number) => {
    const params = new URLSearchParams();
    if (nextA) params.set("a", String(nextA));
    if (nextB) params.set("b", String(nextB));
    if (season) params.set("season", String(season));
    router.push(`/compare/players?${params.toString()}`);
  };

  return (
    <div className="space-y-5">
      <section aria-label="Page introduction" className="flex items-baseline justify-between">
        <h1 className="text-lg font-semibold tracking-tight">Player comparison</h1>
        <span className="text-xs text-faint">per-90 metrics · rule-based verdicts</span>
      </section>

      <Card>
        <CardContent className="grid gap-3 py-4 sm:grid-cols-2">
          <EntityPicker
            kind="player"
            label="Player A"
            value={a ? { id: a, name: query.data?.subject_a.name ?? `Player ${a}` } : null}
            onSelect={(hit) => navigate(hit.id, b)}
          />
          <EntityPicker
            kind="player"
            label="Player B"
            value={b ? { id: b, name: query.data?.subject_b.name ?? `Player ${b}` } : null}
            onSelect={(hit) => navigate(a, hit.id)}
          />
        </CardContent>
      </Card>

      {!a || !b ? (
        <Card>
          <CardContent>
            <EmptyState>Pick two players to compare their output per 90 minutes and season averages.</EmptyState>
          </CardContent>
        </Card>
      ) : query.isLoading ? (
        <Card>
          <CardContent>
            <ListSkeleton rows={4} />
          </CardContent>
        </Card>
      ) : query.isError || !query.data ? (
        <ErrorState message="Could not load the comparison." />
      ) : (
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Verdict</CardTitle>
              <form
                className="flex items-center gap-1"
                onSubmit={(event) => {
                  event.preventDefault();
                  const params = new URLSearchParams({ a: String(a), b: String(b) });
                  const value = seasonInput.trim() || (season ? String(season) : "");
                  if (value) params.set("season", value);
                  router.push(`/compare/players?${params.toString()}`);
                }}
              >
                <label htmlFor="player-compare-season" className="sr-only">Season</label>
                <input
                  id="player-compare-season"
                  type="number"
                  inputMode="numeric"
                  autoComplete="off"
                  placeholder={season ? String(season) : "Season"}
                  value={seasonInput}
                  onChange={(event) => setSeasonInput(event.target.value)}
                  className="num w-20 rounded border border-line bg-surface-2 px-2 py-1 text-xs"
                />
                <button type="submit" className="rounded border border-line bg-surface-2 px-2 py-1 text-xs hover:border-accent">
                  Go
                </button>
              </form>
            </CardHeader>
            <CardContent className="space-y-3">
              <p className="text-base font-semibold">{query.data.verdict.text}</p>
              <ul className="space-y-1.5">
                {query.data.claims.map((claim) => (
                  <li key={claim.metric} className="rounded border border-line bg-surface-2 px-3 py-2 text-sm">
                    {claim.text}
                  </li>
                ))}
                {query.data.claims.length === 0 ? (
                  <li className="text-sm text-muted">No metric clears its comparison threshold — too close to call.</li>
                ) : null}
              </ul>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Metrics</CardTitle>
              <span className="text-xs text-faint">per-90 rates need minutes data; otherwise N/A</span>
            </CardHeader>
            <CardContent className="px-0 py-0">
              <MetricTable a={query.data.subject_a} b={query.data.subject_b} />
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}

export default function ComparePlayersPage() {
  return (
    <Suspense
      fallback={
        <div className="space-y-3" aria-busy="true">
          <Skeleton className="h-24 w-full" />
          <ListSkeleton rows={4} />
        </div>
      }
    >
      <ComparePlayersContent />
    </Suspense>
  );
}
