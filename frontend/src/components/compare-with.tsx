"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

import { EntityPicker } from "@/components/entity-picker";

/** Entry point from a team/player page into the comparison pages. */
export function CompareWith({
  kind,
  subjectId,
  season,
}: {
  kind: "team" | "player";
  subjectId: string;
  season?: number;
}) {
  const [open, setOpen] = useState(false);
  const router = useRouter();

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="rounded border border-line bg-surface-2 px-2 py-1 text-xs hover:border-accent"
      >
        Compare with…
      </button>
    );
  }
  return (
    <div className="relative z-20 w-56">
      <EntityPicker
        kind={kind}
        label={`Compare ${kind} with`}
        value={null}
        onSelect={(hit) => {
          const params = new URLSearchParams({ a: subjectId, b: String(hit.id) });
          if (season) params.set("season", String(season));
          router.push(`/compare/${kind === "team" ? "teams" : "players"}?${params.toString()}`);
        }}
      />
    </div>
  );
}
