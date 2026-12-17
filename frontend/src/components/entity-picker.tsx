"use client";

import { useState } from "react";
import { useSearch } from "@/lib/queries";
import { useDebouncedValue } from "@/lib/use-debounced-value";
import type { SearchHit } from "@/lib/types";

/** Search-driven subject selector for the comparison pages. */
export function EntityPicker({
  kind,
  value,
  onSelect,
  label,
}: {
  kind: "team" | "player";
  value: { id: number; name: string } | null;
  onSelect: (hit: SearchHit) => void;
  label: string;
}) {
  const [query, setQuery] = useState("");
  const [focused, setFocused] = useState(false);
  const debouncedQuery = useDebouncedValue(query, 200);
  const { data, isFetching } = useSearch(debouncedQuery);
  const hits = (data?.results ?? []).filter((hit) => hit.entity_type === kind);
  const showResults = focused && query.trim().length >= 2;

  return (
    <div className="min-w-0">
      <label className="mb-1 block text-xs uppercase tracking-wide text-faint" htmlFor={`picker-${label}`}>
        {label}
      </label>
      <input
        id={`picker-${label}`}
        type="search"
        role="combobox"
        aria-expanded={showResults}
        aria-autocomplete="list"
        autoComplete="off"
        placeholder={value ? value.name : `Search ${kind}s…`}
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        onFocus={() => setFocused(true)}
        onBlur={() => setFocused(false)}
        onKeyDown={(event) => {
          if (event.key === "Escape") {
            setFocused(false);
            event.currentTarget.blur();
          }
        }}
        className="w-full rounded border border-line bg-surface-2 px-2.5 py-1.5 text-sm placeholder:text-faint focus-visible:border-accent"
      />
      <div
        role="listbox"
        aria-label={`${label} results`}
        className={
          "relative z-20 mt-1 max-h-64 overflow-auto rounded border border-line bg-surface shadow-lg " +
          (showResults ? "" : "hidden")
        }
      >
        {isFetching && hits.length === 0 ? <p className="px-3 py-2 text-sm text-muted">Searching…</p> : null}
        {!isFetching && hits.length === 0 ? (
          <p className="px-3 py-2 text-sm text-muted">No {kind} matches.</p>
        ) : null}
        <ul className="py-1">
          {hits.map((hit) => (
            <li key={`${hit.entity_type}-${hit.id}`} role="presentation">
              <button
                type="button"
                role="option"
                aria-selected={value?.id === hit.id}
                className="flex w-full items-baseline justify-between gap-2 px-3 py-1.5 text-left text-sm hover:bg-surface-2"
                onMouseDown={(event) => {
                  event.preventDefault();
                  onSelect(hit);
                  setQuery("");
                }}
              >
                <span className="truncate">{hit.label}</span>
                <span className="shrink-0 text-xs text-faint">{hit.detail}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
