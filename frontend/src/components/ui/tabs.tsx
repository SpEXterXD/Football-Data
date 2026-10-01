import Link from "next/link";
import { useSearchParams } from "next/navigation";

import { cn } from "@/lib/utils";

export type TabItem = { value: string; label: string };

/**
 * URL-carried tab state (spec §5.5): the active tab is a `?tab=` query param so
 * views are linkable and back/forward work. Rendered as links, keyboard-native.
 */
export function UrlTabs({
  items,
  param = "tab",
  currentValue,
  basePath,
  extraParams,
  ariaLabel,
}: {
  items: TabItem[];
  param?: string;
  currentValue: string;
  basePath: string;
  extraParams?: Record<string, string | undefined>;
  ariaLabel: string;
}) {
  const searchParams = useSearchParams();

  function hrefFor(value: string) {
    const params = new URLSearchParams(searchParams.toString());
    if (value === items[0].value) {
      params.delete(param); // default tab keeps URLs clean
    } else {
      params.set(param, value);
    }
    for (const [key, val] of Object.entries(extraParams ?? {})) {
      if (val === undefined) params.delete(key);
      else params.set(key, val);
    }
    const qs = params.toString();
    return qs ? `${basePath}?${qs}` : basePath;
  }

  return (
    <nav
      aria-label={ariaLabel}
      className="flex gap-1 border-b border-line"
    >
      {items.map((item) => {
        const active = item.value === currentValue;
        return (
          <Link
            key={item.value}
            href={hrefFor(item.value)}
            aria-current={active ? "page" : undefined}
            className={cn(
              "-mb-px border-b-2 px-3 py-2 text-sm",
              active
                ? "border-accent font-medium text-foreground"
                : "border-transparent text-muted hover:border-line hover:text-foreground"
            )}
          >
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}
