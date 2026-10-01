"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";

import { EmptyState, ListSkeleton } from "@/components/feedback";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { useSearch } from "@/lib/queries";
import type { SearchHit } from "@/lib/types";

const ROUTES: Record<SearchHit["entity_type"], string> = {
  team: "team",
  player: "player",
  league: "league",
  fixture: "match",
};

const GROUP_ORDER: SearchHit["entity_type"][] = ["team", "player", "league", "fixture"];
const GROUP_LABELS: Record<SearchHit["entity_type"], string> = {
  team: "Teams",
  player: "Players",
  league: "Leagues",
  fixture: "Matches",
};

function SearchPageContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const urlQuery = searchParams.get("q") ?? "";
  const [input, setInput] = useState(urlQuery);

  useEffect(() => {
    setInput(urlQuery);
  }, [urlQuery]);

  const query = useSearch(urlQuery);
  const results = query.data?.results ?? [];
  const grouped = GROUP_ORDER.map((type) => ({
    type,
    rows: results.filter((hit) => hit.entity_type === type),
  })).filter((group) => group.rows.length > 0);

  return (
    <div className="space-y-5">
      <section aria-label="Page introduction" className="flex items-baseline justify-between">
        <h1 className="text-lg font-semibold tracking-tight">Search</h1>
        <span className="text-xs text-faint">teams, players, leagues, and matches</span>
      </section>

      <form
        aria-label="Site search"
        onSubmit={(event) => {
          event.preventDefault();
          const value = input.trim();
          router.push(value ? `/search?q=${encodeURIComponent(value)}` : "/search");
        }}
      >
        <label htmlFor="search-page-input" className="sr-only">
          Search query
        </label>
        <input
          id="search-page-input"
          type="search"
          autoComplete="off"
          autoFocus
          placeholder="Type at least 2 characters…"
          value={input}
          onChange={(event) => setInput(event.target.value)}
          className="w-full rounded border border-line bg-surface-2 px-3 py-2.5 text-sm focus-visible:border-accent"
        />
      </form>

      {urlQuery.trim().length < 2 ? (
        <Card>
          <CardContent>
            <EmptyState>Type a team, player, league, or match to search the current data.</EmptyState>
          </CardContent>
        </Card>
      ) : query.isLoading ? (
        <ListSkeleton rows={5} />
      ) : grouped.length === 0 ? (
        <Card>
          <CardContent>
            <EmptyState>No matches for “{urlQuery}”.</EmptyState>
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {grouped.map((group) => (
            <Card key={group.type}>
              <CardContent className="py-2">
                <h2 className="border-b border-line py-2 text-xs uppercase tracking-wide text-faint">
                  {GROUP_LABELS[group.type]}
                </h2>
                <ul>
                  {group.rows.map((hit) => (
                    <li key={`${hit.entity_type}-${hit.id}`}>
                      <Link
                        href={`/${ROUTES[hit.entity_type]}/${hit.id}`}
                        className="flex items-baseline justify-between gap-3 border-b border-line/50 py-2 text-sm last:border-0 hover:text-accent"
                      >
                        <span className="truncate font-medium">{hit.label}</span>
                        <span className="shrink-0 truncate text-xs text-faint">{hit.detail}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

export default function SearchPage() {
  return (
    <Suspense
      fallback={
        <div className="space-y-3" aria-busy="true">
          <Skeleton className="h-10 w-full" />
          <ListSkeleton rows={4} />
        </div>
      }
    >
      <SearchPageContent />
    </Suspense>
  );
}
