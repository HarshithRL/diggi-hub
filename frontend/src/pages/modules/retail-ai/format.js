// Pure formatting helpers following dashboard-design rules:
// - tabular figures, right-aligned numbers
// - compact values truncate rather than round up (€999,999 -> €999.9K)
// - '—' for missing data, never fake 0 or 0%
// - '<0.1%' below 0.1%

export function isNum(v) {
  return typeof v === "number" && Number.isFinite(v);
}

export function fmtEur(value) {
  if (!isNum(value)) return "—";
  const sign = value < 0 ? "-" : "";
  const abs = Math.abs(value);
  if (abs >= 1_000_000) {
    const m = Math.floor((abs / 1_000_000) * 100) / 100;
    return `${sign}€${m.toFixed(m >= 10 ? 1 : 2)}M`;
  }
  if (abs >= 1_000) {
    const k = Math.floor((abs / 1_000) * 10) / 10;
    return `${sign}€${k >= 100 ? Math.floor(k) : k.toFixed(1)}k`;
  }
  return `${sign}€${Math.round(abs).toLocaleString("en-GB")}`;
}

export function fmtEurM(millions) {
  if (!isNum(millions)) return "—";
  const sign = millions < 0 ? "-" : "";
  const abs = Math.abs(millions);
  if (abs >= 1) return `${sign}€${abs.toFixed(2)}M`;
  return fmtEur(millions * 1_000_000);
}

export function fmtEurExact(value) {
  if (!isNum(value)) return "—";
  return `€${Math.round(value).toLocaleString("en-GB")}`;
}

export function fmtInt(value) {
  if (!isNum(value)) return "—";
  return Math.round(value).toLocaleString("en-GB");
}

export function fmtCompactInt(value) {
  if (!isNum(value)) return "—";
  const abs = Math.abs(value);
  const sign = value < 0 ? "-" : "";
  if (abs >= 1_000_000) return `${sign}${(Math.floor((abs / 1_000_000) * 100) / 100).toFixed(2)}M`;
  if (abs >= 1_000) return `${sign}${(Math.floor((abs / 1_000) * 10) / 10).toFixed(abs >= 100_000 ? 0 : 1)}k`;
  return `${sign}${Math.round(abs)}`;
}

export function fmtPct(ratio, digits = 1) {
  if (!isNum(ratio)) return "—";
  const pctVal = ratio * 100;
  if (pctVal > 0 && pctVal < 0.1) return "<0.1%";
  return `${pctVal.toFixed(digits)}%`;
}

export function fmtPctInt(ratio) {
  if (!isNum(ratio)) return "—";
  const pctVal = ratio * 100;
  if (pctVal > 0 && pctVal < 1) return "<1%";
  return `${Math.round(pctVal)}%`;
}

export function fmtRatio(value, digits = 3) {
  if (!isNum(value)) return "—";
  return value.toFixed(digits);
}

export function fmtDateShort(iso) {
  if (!iso) return "—";
  return String(iso).slice(0, 10);
}

export function fmtTimestamp(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso).slice(0, 16);
  return d.toLocaleString("en-GB", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

export function humanizeAction(code) {
  return String(code || "—")
    .replace(/_/g, " ")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export function humanizeModel(name) {
  if (name === "xgboost_calibrated") return "XGBoost (calibrated)";
  if (name === "logistic_regression") return "Logistic regression";
  if (name === "rule_gap") return "Rule baseline (gap_vs_typical)";
  return String(name || "—");
}

export function humanizeCustomerType(code) {
  const map = {
    NAT_DIST: "National distributor",
    REG_MERCH: "Regional merchant",
    INSTALLER: "Installer / contractor",
    PREFAB_OEM: "Prefab / OEM",
    RETAIL: "Retail chain",
    LARGE_CONTR: "Large contractor",
    EXPORT: "Export agent",
  };
  return map[code] || code || "—";
}
