import { useCallback } from "react";
import { useSearchParams } from "react-router-dom";

export const DEFAULT_PLANT = "delfzijl";
const STORE_KEY = "cost.plant";

function readStored() {
  try {
    return window.localStorage.getItem(STORE_KEY);
  } catch {
    return null;
  }
}

function store(plant) {
  try {
    window.localStorage.setItem(STORE_KEY, plant);
  } catch {
    /* private mode: the ?plant= link still carries the choice */
  }
}

/** One plant selection for every cost page: ?plant= first, then the last choice, then the default. */
export function usePlant() {
  const [params, setParams] = useSearchParams();
  const plant = params.get("plant") || readStored() || DEFAULT_PLANT;
  const setPlant = useCallback(
    (id) => {
      store(id);
      setParams((prev) => {
        const next = new URLSearchParams(prev);
        next.set("plant", id);
        return next;
      });
    },
    [setParams],
  );
  return [plant, setPlant];
}

/** Query string that keeps the current plant on links between cost pages. */
export function usePlantQuery() {
  const [params] = useSearchParams();
  const plant = params.get("plant") || readStored();
  return plant ? `?plant=${encodeURIComponent(plant)}` : "";
}

export function PlantSwitch({ plants, plant, onChange }) {
  return (
    <div className="cd-seg" role="group" aria-label="Plant">
      {(plants || [{ id: plant, name: plant }]).map((p) => (
        <button
          key={p.id}
          type="button"
          className={"cd-seg-btn" + (p.id === plant ? " on" : "")}
          onClick={() => onChange(p.id)}
          title={p.live === false ? "Workbook figures only: no live Databricks scope yet" : undefined}
        >
          {p.name}
        </button>
      ))}
    </div>
  );
}

const SOURCE_LABEL = { databricks: "Live · Databricks", mixed: "Partly live", workbook: "Workbook", derived: "Derived" };

export function SourceBadge({ source }) {
  const s = source || "workbook";
  return <span className={"cd-src-badge is-" + s}>{SOURCE_LABEL[s] || s}</span>;
}

export function eur(v, digits) {
  if (v === null || v === undefined || Number.isNaN(v)) return "–";
  const a = Math.abs(v);
  const sign = v < 0 ? "−" : "";
  if (a >= 1e6) return `${sign}€${(a / 1e6).toFixed(digits ?? 2)}M`;
  if (a >= 1e3) return `${sign}€${(a / 1e3).toFixed(digits ?? 1)}k`;
  return `${sign}€${a.toFixed(0)}`;
}
