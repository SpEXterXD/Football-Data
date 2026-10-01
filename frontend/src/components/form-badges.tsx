import { cn } from "@/lib/utils";

const resultTone: Record<"W" | "D" | "L", string> = {
  W: "bg-positive/15 text-positive",
  D: "bg-warning/15 text-warning",
  L: "bg-negative/15 text-negative",
};

export function FormBadges({ form, className }: { form: string | null | undefined; className?: string }) {
  if (!form) {
    return <span className="text-sm text-faint">—</span>;
  }
  const results = form
    .split("")
    .filter((r): r is "W" | "D" | "L" => r === "W" || r === "D" || r === "L");
  return (
    <span className={cn("inline-flex gap-1", className)} aria-label={`Recent form: ${results.join(", ")}`}>
      {results.map((result, index) => (
        <span
          key={index}
          className={cn(
            "num inline-flex h-5 w-5 items-center justify-center rounded-sm text-xs font-semibold",
            resultTone[result]
          )}
        >
          {result}
        </span>
      ))}
    </span>
  );
}
