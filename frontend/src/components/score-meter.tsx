import { cn } from "@/lib/utils";

const LABELS: Record<string, string> = {
  attack: "Attack",
  chance_creation: "Chance creation",
  finishing: "Finishing",
  progression: "Progression",
  defense: "Defense",
  consistency: "Consistency",
  recent_form: "Recent form",
};

/** One explainable score component: label, 0-100 meter, weight tag. */
export function ScoreMeter({ label, component }: { label: string; component: { score: number | null; weight: number } }) {
  const score = component.score;
  const weightPct = Math.round(component.weight * 100);
  return (
    <div>
      <div className="flex items-baseline justify-between text-sm">
        <span className="truncate">
          {LABELS[label] ?? label}
          {weightPct > 0 ? <span className="ml-1 text-xs text-faint">({weightPct}%)</span> : null}
        </span>
        <span className={cn("num shrink-0 font-semibold", score === null && "text-faint")}>
          {score === null ? "N/A" : Math.round(score)}
        </span>
      </div>
      <div
        className="mt-1 h-1.5 overflow-hidden rounded bg-surface-2"
        role="img"
        aria-label={`${LABELS[label] ?? label}: ${score === null ? "not available" : `${Math.round(score)} out of 100`}`}
      >
        {score === null ? (
          <div className="h-full w-full bg-faint/25" aria-hidden="true" />
        ) : (
          <div
            className="h-full origin-left bg-accent transition-transform duration-500 motion-reduce:transition-none"
            style={{ width: "100%", transform: `scaleX(${score / 100})` }}
          />
        )}
      </div>
    </div>
  );
}

export function ScoreDial({ score, label }: { score: number | null; label: string }) {
  return (
    <div className="flex flex-col items-center justify-center rounded border border-line bg-surface-2 px-4 py-3">
      {score === null ? (
        <span className="num text-3xl font-bold text-faint">—</span>
      ) : (
        <span className="num text-3xl font-bold">{Math.round(score)}</span>
      )}
      <span className="mt-0.5 text-xs uppercase tracking-wide text-faint">{label}</span>
      {score === null ? null : (
        <span className="sr-only">{`${label}: ${Math.round(score)} out of 100`}</span>
      )}
    </div>
  );
}

const CONFIDENCE_TONE: Record<string, string> = {
  high: "bg-positive/15 text-positive",
  medium: "bg-warning/15 text-warning",
  low: "bg-negative/15 text-negative",
};

export function ConfidenceBadge({ confidence }: { confidence: string | null }) {
  if (!confidence) return null;
  return (
    <span
      className={cn("rounded px-2 py-0.5 text-xs font-medium", CONFIDENCE_TONE[confidence])}
      title="Sample size behind this score"
    >
      {confidence} confidence
    </span>
  );
}
