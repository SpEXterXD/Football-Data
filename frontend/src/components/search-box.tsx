"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { useSearch } from "@/lib/queries";
import { useDebouncedValue } from "@/lib/use-debounced-value";
import type { SearchHit } from "@/lib/types";

const ROUTES: Record<SearchHit["entity_type"], string> = {
  team: "team",
  player: "player",
  league: "league",
  fixture: "match",
};

export function SearchBox() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [focused, setFocused] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const debouncedQuery = useDebouncedValue(query, 200);
  const { data, isFetching } = useSearch(debouncedQuery);

  const hits = data?.results ?? [];
  const showResults = focused && query.trim().length >= 2;

  return (
    <form
      role="search"
      onSubmit={(event) => {
        event.preventDefault();
        if (query.trim().length >= 2) {
          setFocused(false);
          router.push(`/search?q=${encodeURIComponent(query.trim())}`);
        }
      }}
    >
      <div className="relative">
        <label htmlFor="global-search" className="sr-only">
          Search teams, players, and leagues
        </label>
        <input
          ref={inputRef}
          id="global-search"
          type="search"
          role="combobox"
          aria-expanded={showResults}
          aria-controls="search-results"
          aria-autocomplete="list"
          autoComplete="off"
          placeholder="Search teams, players…"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          onKeyDown={(event) => {
            if (event.key === "Escape") {
              setFocused(false);
              inputRef.current?.blur();
            }
          }}
          className="w-48 rounded border border-line bg-surface-2 px-2.5 py-1.5 text-sm placeholder:text-faint focus-visible:border-accent sm:w-60"
        />
        <div
          id="search-results"
          role="listbox"
          aria-live="polite"
          aria-label="Search results"
          className={
            "absolute right-0 top-full z-40 mt-1 w-72 rounded border border-line bg-surface shadow-lg " +
            (showResults ? "" : "hidden")
          }
        >
          {showResults && isFetching && hits.length === 0 ? (
            <p className="px-3 py-2 text-sm text-muted">Searching…</p>
          ) : null}
          {showResults && !isFetching && hits.length === 0 ? (
            <p className="px-3 py-2 text-sm text-muted">No matches.</p>
          ) : null}
          <ul className="max-h-72 overflow-auto py-1">
            {hits.map((hit) => (
              <li key={`${hit.entity_type}-${hit.id}`} role="presentation">
                <Link
                  href={`/${ROUTES[hit.entity_type]}/${hit.id}`}
                  role="option"
                  aria-selected={false}
                  className="flex items-baseline justify-between gap-2 px-3 py-1.5 text-sm hover:bg-surface-2"
                  onMouseDown={(event) => event.preventDefault()}
                >
                  <span className="truncate">{hit.label}</span>
                  <span className="shrink-0 text-xs uppercase tracking-wide text-faint">
                    {hit.entity_type}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </form>
  );
}
