import Link from "next/link";

import { StatusBadge } from "@/components/status-badge";
import { formatKickoff } from "@/lib/format";
import type { Fixture } from "@/lib/types";

export function FixtureRow({ fixture, withDate = false }: { fixture: Fixture; withDate?: boolean }) {
  const score =
    fixture.home_goals !== null && fixture.away_goals !== null
      ? `${fixture.home_goals}–${fixture.away_goals}`
      : "vs";
  return (
    <tr className="border-b border-line/60 last:border-0 hover:bg-surface-2">
      <td className="num whitespace-nowrap px-3 py-2 text-xs text-muted">
        {formatKickoff(fixture.date_utc, { withDate })}
      </td>
      <td className="max-w-[11rem] px-3 py-2 text-sm">
        <Link href={`/team/${fixture.home_team.id}`} className="block truncate hover:text-accent">
          {fixture.home_team.name ?? "—"}
        </Link>
      </td>
      <td className="num whitespace-nowrap px-2 py-2 text-center text-sm font-semibold">
        <Link href={`/match/${fixture.id}`} className="hover:text-accent">
          {score}
        </Link>
      </td>
      <td className="max-w-[11rem] px-3 py-2 text-sm">
        <Link href={`/team/${fixture.away_team.id}`} className="block truncate hover:text-accent">
          {fixture.away_team.name ?? "—"}
        </Link>
      </td>
      <td className="px-3 py-2 text-right">
        <StatusBadge status={fixture.status.short} elapsed={fixture.status.elapsed} />
      </td>
    </tr>
  );
}

export function FixtureTable({
  fixtures,
  withDate = false,
  caption,
}: {
  fixtures: Fixture[];
  withDate?: boolean;
  caption?: string;
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        {caption ? <caption className="sr-only">{caption}</caption> : null}
        <thead>
          <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-faint">
            <th scope="col" className="px-3 py-1.5 font-medium">Kick-off</th>
            <th scope="col" className="px-3 py-1.5 font-medium">Home</th>
            <th scope="col" className="px-2 py-1.5 text-center font-medium">Score</th>
            <th scope="col" className="px-3 py-1.5 font-medium">Away</th>
            <th scope="col" className="px-3 py-1.5 text-right font-medium">Status</th>
          </tr>
        </thead>
        <tbody>
          {fixtures.map((fixture) => (
            <FixtureRow key={fixture.id} fixture={fixture} withDate={withDate} />
          ))}
        </tbody>
      </table>
    </div>
  );
}
