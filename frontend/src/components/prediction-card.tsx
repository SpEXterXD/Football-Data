"use client";

import { ConfidenceBadge } from "@/components/score-meter";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { formatRating, orDash } from "@/lib/format";
import type { FixturePrediction } from "@/lib/types";

const RESPONSIBLE_BANNER =
  "Predictions are probabilistic estimates based on historical and current data. They are not guaranteed outcomes.";

function ProbabilityColumn({ label, value, highlight }: { label: string; value: number | null; highlight?: boolean }) {
  return (
    <div className={highlight ? "rounded bg-surface-2 px-3 py-2" : "px-3 py-2"}>
      <p className="num text-xl font-semibold">{value === null ? "—" : `${Math.round(value * 100)}%`}</p>
      <p className="text-xs uppercase tracking-wide text-faint">{label}</p>
    </div>
  );
}

export function PredictionBanner({ text }: { text?: string }) {
  return (
    <p className="rounded border border-line bg-surface-2 px-3 py-2 text-xs text-muted" role="note">
      ⚠ {text ?? RESPONSIBLE_BANNER}
    </p>
  );
}

/** Our Poisson model output — clearly separated from any provider signal. */
export function PredictionCard({ prediction }: { prediction: FixturePrediction }) {
  const { model, external, banner } = prediction;
  const probs = model.probabilities;
  const best = Math.max(probs.home ?? 0, probs.draw ?? 0, probs.away ?? 0);

  return (
    <div className="space-y-3">
      <Card>
        <CardHeader>
          <CardTitle>Model prediction</CardTitle>
          <span className="text-xs text-faint">{model.model_version} · derived from match data</span>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex items-center justify-center gap-2">
            <span className="text-sm text-muted">Most likely score</span>
            <span className="num text-2xl font-bold">{orDash(model.predicted_score)}</span>
          </div>
          <div className="grid grid-cols-3 divide-x divide-line">
            <ProbabilityColumn label={model.home_team?.name ?? "Home"} value={probs.home} highlight={probs.home === best} />
            <ProbabilityColumn label="Draw" value={probs.draw} highlight={probs.draw === best} />
            <ProbabilityColumn label={model.away_team?.name ?? "Away"} value={probs.away} highlight={probs.away === best} />
          </div>
          <dl className="grid grid-cols-2 gap-2 text-sm">
            <div className="rounded border border-line bg-surface-2 px-2 py-1.5">
              <dt className="text-xs text-faint">Expected goals (home)</dt>
              <dd className="num font-semibold">{model.expected_goals.home === null ? "—" : formatRating(model.expected_goals.home)}</dd>
            </div>
            <div className="rounded border border-line bg-surface-2 px-2 py-1.5">
              <dt className="text-xs text-faint">Expected goals (away)</dt>
              <dd className="num font-semibold">{model.expected_goals.away === null ? "—" : formatRating(model.expected_goals.away)}</dd>
            </div>
          </dl>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 rounded border border-line bg-surface-2 px-2.5 py-2 text-sm">
            <span>
              Over 2.5:{" "}
              <span className="num font-semibold">
                {model.over_under_2_5 === null ? "N/A" : `${Math.round(model.over_under_2_5 * 100)}%`}
              </span>
            </span>
            <span>
              BTTS:{" "}
              <span className="num font-semibold">
                {model.btts === null ? "N/A" : `${Math.round(model.btts * 100)}%`}
              </span>
            </span>
            <ConfidenceBadge confidence={model.confidence} />
          </div>
          <PredictionBanner text={banner} />
        </CardContent>
      </Card>

      {external ? (
        <Card>
          <CardHeader>
            <CardTitle>{external.label}</CardTitle>
            <span className="text-xs text-faint">third-party estimate · {external.provider}</span>
          </CardHeader>
          <CardContent className="space-y-2">
            {external.advice ? (
              <p className="text-sm">
                <span className="font-medium">Advice:</span> {external.advice}
              </p>
            ) : null}
            {external.probabilities ? (
              <div className="grid grid-cols-3 divide-x divide-line">
                <ProbabilityColumn label="Home" value={external.probabilities.home ?? null} />
                <ProbabilityColumn label="Draw" value={external.probabilities.draw ?? null} />
                <ProbabilityColumn label="Away" value={external.probabilities.away ?? null} />
              </div>
            ) : null}
            <p className="text-xs text-faint">
              Shown for reference only — never merged with our model output.
            </p>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
