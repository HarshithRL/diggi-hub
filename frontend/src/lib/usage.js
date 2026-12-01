// Formats GET /api/me/usage for the Profile "Usage" card.

const COMPACT = new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 });

export function formatCount(value) {
  const n = Number(value);
  if (!Number.isFinite(n) || n < 0) return "0";
  return COMPACT.format(n);
}

export function formatPeriod(period) {
  const match = /^(\d{4})-(\d{2})$/.exec(period || "");
  if (!match) return "this month";
  const date = new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, 1));
  return date.toLocaleString("en", { month: "long", year: "numeric", timeZone: "UTC" });
}

export function usageBars(summary) {
  const rows = (summary?.by_module || []).filter((row) => Number(row.tokens) > 0);
  const total = rows.reduce((sum, row) => sum + Number(row.tokens), 0);
  if (!total) return [];
  return rows.map((row) => ({
    id: row.slug,
    name: row.name,
    tokens: formatCount(row.tokens),
    pct: Math.round((Number(row.tokens) / total) * 1000) / 10,
  }));
}
