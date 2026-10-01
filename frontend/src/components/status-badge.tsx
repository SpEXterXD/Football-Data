import { Badge } from "@/components/ui/badge";

const LIVE_STATUSES = new Set(["1H", "HT", "2H", "ET", "BT", "P", "LIVE"]);

export function StatusBadge({ status, elapsed }: { status: string | null; elapsed?: number | null }) {
  if (!status) {
    return <Badge tone="neutral">—</Badge>;
  }
  if (LIVE_STATUSES.has(status)) {
    return (
      <Badge tone="warning">
        <span aria-hidden="true" className="inline-block h-1.5 w-1.5 rounded-full bg-warning" />
        {status === "HT" ? "HT" : status === "1H" || status === "2H" ? `${elapsed ?? ""}′` : status}
      </Badge>
    );
  }
  if (status === "FT" || status === "AET" || status === "PEN") {
    return <Badge tone="neutral">{status}</Badge>;
  }
  if (status === "NS") {
    return <Badge tone="accent">Scheduled</Badge>;
  }
  return <Badge tone="neutral">{status}</Badge>;
}
