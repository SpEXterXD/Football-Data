import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { ComparisonClaim, ComparisonVerdict } from "@/lib/types";

/** Rule-table verdict + claims list shared by both comparison pages. */
export function VerdictCard({
  verdict,
  claims,
  header,
  emptyText = "No metric clears its comparison threshold — too close to call.",
}: {
  verdict: ComparisonVerdict;
  claims: ComparisonClaim[];
  header?: React.ReactNode;
  emptyText?: string;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Verdict</CardTitle>
        {header}
      </CardHeader>
      <CardContent className="space-y-3">
        <p className="text-base font-semibold">{verdict.text}</p>
        <ul className="space-y-1.5">
          {claims.map((claim) => (
            <li key={claim.metric} className="rounded border border-line bg-surface-2 px-3 py-2 text-sm">
              {claim.text}
            </li>
          ))}
          {claims.length === 0 ? <li className="text-sm text-muted">{emptyText}</li> : null}
        </ul>
      </CardContent>
    </Card>
  );
}
