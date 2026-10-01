import type { Insight } from "@/lib/types";
import { cn } from "@/lib/utils";
import Link from "next/link";

const severityTone: Record<Insight["severity"], string> = {
  positive: "border-positive/30 bg-positive/5",
  negative: "border-negative/30 bg-negative/5",
  warning: "border-warning/30 bg-warning/5",
  info: "border-line bg-surface-2",
};

const severityDot: Record<Insight["severity"], string> = {
  positive: "bg-positive",
  negative: "bg-negative",
  warning: "bg-warning",
  info: "bg-accent",
};

export function InsightCard({ insight }: { insight: Insight }) {
  const href =
    insight.entity_type === "team" ? `/team/${insight.entity_id}` : `/player/${insight.entity_id}`;
  return (
    <Link
      href={href}
      className={cn(
        "block rounded border px-3 py-2.5 hover:bg-surface-2",
        severityTone[insight.severity]
      )}
    >
      <div className="flex items-center gap-2">
        <span aria-hidden="true" className={cn("h-1.5 w-1.5 shrink-0 rounded-full", severityDot[insight.severity])} />
        <span className="truncate text-sm font-medium">{insight.title}</span>
        <span className="num ml-auto shrink-0 text-xs text-faint">
          {insight.code === "team_win_streak"
            ? `${insight.evidence.wins}/${insight.evidence.window}`
            : insight.code === "team_conceded_streak"
              ? `${insight.evidence.consecutive_conceded} matches`
              : insight.code === "player_goal_streak"
                ? `${insight.evidence.goals} goals`
                : null}
        </span>
      </div>
      <p className="mt-1 text-sm text-muted">{insight.body}</p>
    </Link>
  );
}
