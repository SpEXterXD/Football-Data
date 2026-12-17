const timeFormatter = new Intl.DateTimeFormat(undefined, {
  hour: "2-digit",
  minute: "2-digit",
});

const dateTimeFormatter = new Intl.DateTimeFormat(undefined, {
  weekday: "short",
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
});

const dateFormatter = new Intl.DateTimeFormat(undefined, {
  day: "numeric",
  month: "short",
});

export function formatKickoff(dateISO: string | null, { withDate = false } = {}): string {
  if (!dateISO) return "—";
  const date = new Date(dateISO);
  if (Number.isNaN(date.getTime())) return "—";
  return withDate ? dateTimeFormatter.format(date) : timeFormatter.format(date);
}

export function formatDateShort(dateISO: string | null): string {
  if (!dateISO) return "—";
  const date = new Date(dateISO);
  if (Number.isNaN(date.getTime())) return "—";
  return dateFormatter.format(date);
}

export function todayISO(): string {
  const now = new Date();
  const offset = now.getTimezoneOffset() * 60_000;
  return new Date(now.getTime() - offset).toISOString().slice(0, 10);
}

export function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return new Intl.NumberFormat().format(value);
}

export function orDash(value: string | number | null | undefined, suffix = ""): string {
  if (value === null || value === undefined || value === "") return "—";
  return `${value}${suffix}`;
}

export function formatRating(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return new Intl.NumberFormat(undefined, {
    minimumFractionDigits: 1,
    maximumFractionDigits: 2,
  }).format(value);
}

export function parsePositiveInt(raw: string | null): number | undefined {
  if (!raw) return undefined;
  const parsed = Number(raw);
  return Number.isInteger(parsed) && parsed > 0 ? parsed : undefined;
}

export function parseSeasonParam(raw: string | null): number | undefined {
  const parsed = parsePositiveInt(raw);
  return parsed !== undefined && parsed > 1900 ? parsed : undefined;
}
