"use client";

import { AnimatedNumber } from "@/components/animated-number";
import { orDash } from "@/lib/format";

/** Two-sided share bar (possession-style). Animates transform only, honors reduced motion. */
export function ShareBar({
  label,
  leftValue,
  rightValue,
  leftLabel,
  rightLabel,
}: {
  label: string;
  leftValue: number | null;
  rightValue: number | null;
  leftLabel: string;
  rightLabel: string;
}) {
  const left = leftValue ?? 0;
  const right = rightValue ?? 0;
  const total = left + right;
  const leftPct = total > 0 ? Math.round((left / total) * 100) : 50;

  return (
    <div>
      <div className="flex items-baseline justify-between text-sm">
        <span className="num font-semibold">
          {leftValue === null ? orDash(null) : `${leftPct}%`}
          <span className="sr-only"> — {leftLabel}</span>
        </span>
        <span className="text-xs uppercase tracking-wide text-faint">{label}</span>
        <span className="num font-semibold">
          {rightValue === null ? orDash(null) : `${100 - leftPct}%`}
          <span className="sr-only"> — {rightLabel}</span>
        </span>
      </div>
      <div
        className="mt-1 flex h-1.5 overflow-hidden rounded bg-surface-2"
        role="img"
        aria-label={`${label}: ${leftLabel} ${leftPct} percent, ${rightLabel} ${100 - leftPct} percent`}
      >
        <div
          className="h-full origin-left bg-accent transition-transform duration-500 motion-reduce:transition-none"
          style={{ width: "100%", transform: `scaleX(${leftPct / 100})` }}
        />
        <div
          className="h-full flex-1 bg-faint/40"
          aria-hidden="true"
        />
      </div>
      <div className="mt-0.5 flex justify-between text-xs text-faint">
        <span className="truncate">{leftLabel}</span>
        <span className="truncate">{rightLabel}</span>
      </div>
    </div>
  );
}

export function AnimatedStat({
  value,
  label,
}: {
  value: number | null;
  label: string;
}) {
  return (
    <div className="text-center">
      {value === null ? (
        <span className="num text-2xl font-semibold text-muted">—</span>
      ) : (
        <AnimatedNumber value={value} className="text-2xl font-semibold" />
      )}
      <span className="sr-only"> {label}</span>
      <p className="text-xs uppercase tracking-wide text-faint">{label}</p>
    </div>
  );
}
