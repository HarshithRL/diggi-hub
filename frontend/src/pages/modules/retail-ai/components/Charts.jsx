import { fmtDateShort, fmtEur, fmtPctInt } from "../format.js";

export function Sparkline({ data, width = 260, height = 60, color = "var(--brand)" }) {
  if (!data || data.length === 0) return null;
  const max = Math.max(...data);
  const min = Math.min(...data);
  const points = data
    .map((v, i) => {
      const x = (i * (width - 8)) / Math.max(1, data.length - 1) + 4;
      const y = height - 6 - ((v - min) / (max - min || 1)) * (height - 12);
      return `${x},${y}`;
    })
    .join(" ");

  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} className="rt-svg" style={{ maxWidth: width }}>
      <polyline fill="none" stroke={color} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" points={points} />
    </svg>
  );
}

export function HBar({ label, value, max, color = "var(--c1)", right, labelWidth = 132 }) {
  const widthPct = Math.min(100, ((Number(value) || 0) / (max || 1)) * 100);
  return (
    <div className="rt-row is-nowrap" style={{ margin: "7px 0" }}>
      <span
        style={{
          width: labelWidth,
          fontSize: 12.5,
          flexShrink: 0,
          overflow: "hidden",
          textOverflow: "ellipsis",
          whiteSpace: "nowrap",
        }}
        title={label}
      >
        {label}
      </span>
      <div className="rt-hbar-track">
        <i className="rt-hbar-fill" style={{ width: `${widthPct}%`, background: color }} />
      </div>
      <span
        className="rt-sub"
        style={{ width: 122, textAlign: "right", flexShrink: 0, fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap" }}
      >
        {right}
      </span>
    </div>
  );
}

export function TrendAreaChart({ series, valueKey = "revenue_at_risk_m_eur", labelSuffix = "M" }) {
  if (!series || series.length === 0) return <div className="rt-sub">No trend data available.</div>;
  const W = 520;
  const H = 148;
  const padL = 44;
  const padR = 16;
  const padT = 14;
  const padB = 26;
  const vals = series.map((s) => Number(s[valueKey]) || 0);
  const maxV = Math.max(...vals, 1);
  const minV = Math.min(...vals, 0);
  const span = maxV - minV || 1;

  const xAt = (i) => padL + (i * (W - padL - padR)) / Math.max(1, series.length - 1);
  const yAt = (v) => H - padB - ((v - minV) / span) * (H - padT - padB);

  // Split test (solid muted) vs score (accent)
  const scoreIdx = series.findIndex((s) => s.split === "score");
  const allPts = series.map((s, i) => `${xAt(i)},${yAt(Number(s[valueKey]) || 0)}`).join(" ");
  const scorePts =
    scoreIdx >= 0
      ? series
          .slice(Math.max(0, scoreIdx - 1))
          .map((s, i) => `${xAt(Math.max(0, scoreIdx - 1) + i)},${yAt(Number(s[valueKey]) || 0)}`)
          .join(" ")
      : "";

  const ticks = [0, Math.floor((series.length - 1) / 2), series.length - 1].filter(
    (v, i, a) => a.indexOf(v) === i,
  );

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="rt-svg">
      <line x1={padL} y1={yAt(maxV)} x2={W - padR} y2={yAt(maxV)} className="rt-axis" strokeDasharray="3 3" />
      <line x1={padL} y1={H - padB} x2={W - padR} y2={H - padB} className="rt-axis" />
      <text x="2" y={yAt(maxV) + 4}>{`€${maxV.toFixed(0)}${labelSuffix}`}</text>
      <text x="2" y={H - padB}>{`€${minV.toFixed(0)}${labelSuffix}`}</text>
      <polyline fill="none" stroke="var(--muted)" strokeWidth="2" points={allPts} />
      {scorePts ? <polyline fill="none" stroke="var(--brand)" strokeWidth="2.8" points={scorePts} /> : null}
      {series.map((s, i) => (
        <circle
          key={`${s.as_of_date}-${i}`}
          cx={xAt(i)}
          cy={yAt(Number(s[valueKey]) || 0)}
          r={i === series.length - 1 ? 4.2 : 2.5}
          fill={s.split === "score" ? "var(--brand)" : "var(--muted)"}
        >
          <title>{`${s.as_of_date} (${s.split}): €${(Number(s[valueKey]) || 0).toFixed(2)}M · ${s.high_risk_customers} High`}</title>
        </circle>
      ))}
      {ticks.map((i) => (
        <text key={i} x={Math.max(padL, xAt(i) - 24)} y={H - 8}>
          {fmtDateShort(series[i].as_of_date).slice(0, 7)}
        </text>
      ))}
    </svg>
  );
}

export function OrderBars({ series }) {
  if (!series || series.length === 0) return <div className="rt-sub">No recent order history.</div>;
  const W = 420;
  const H = 128;
  const max = Math.max(...series.map((s) => Number(s.order_value_eur) || 0), 1);
  const step = Math.floor((W - 20) / Math.max(series.length, 1));
  const barW = Math.max(10, Math.min(24, step - 6));

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="rt-svg">
      {series.map((s, i) => {
        const val = Number(s.order_value_eur) || 0;
        const barH = (val / max) * (H - 36);
        const x = 12 + i * step;
        const y = H - 22 - barH;
        const isRecent = i >= series.length - 3;
        const label = String(s.month || "").slice(5, 7);
        return (
          <g key={s.month || i}>
            <rect
              x={x}
              y={y}
              width={barW}
              height={Math.max(2, barH)}
              rx="3"
              fill={isRecent ? "var(--brand)" : "color-mix(in srgb, var(--c1) 62%, transparent)"}
            >
              <title>{`${String(s.month || "").slice(0, 7)}: ${fmtEur(val)} (${s.order_count || 0} orders)`}</title>
            </rect>
            <text x={x + Math.max(0, barW / 2 - 6)} y={H - 6}>
              {label}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

export function DivergingBar({ name, value, maxAbs, right }) {
  const pctWidth = Math.min(50, (Math.abs(Number(value) || 0) / (maxAbs || 0.01)) * 50);
  const style =
    (Number(value) || 0) >= 0
      ? { left: "50%", width: `${pctWidth}%`, background: "var(--danger)" }
      : { right: "50%", width: `${pctWidth}%`, background: "var(--success)" };

  return (
    <div className="rt-row is-nowrap" style={{ margin: "6px 0" }}>
      <span
        style={{
          width: 196,
          fontSize: 12.2,
          flexShrink: 0,
          overflow: "hidden",
          textOverflow: "ellipsis",
          whiteSpace: "nowrap",
          fontFamily: "var(--mono)",
        }}
        title={name}
      >
        {name}
      </span>
      <div className="rt-div-track">
        <span className="rt-div-axis" aria-hidden="true" />
        <i className="rt-div-fill" style={style} />
      </div>
      <span
        className="rt-sub"
        style={{ width: 92, textAlign: "right", flexShrink: 0, fontVariantNumeric: "tabular-nums" }}
      >
        {right}
      </span>
    </div>
  );
}

export function RiskValueScatter({ rows, keyName, filterVal, colorOf, threshold = 0.237, onPick }) {
  const W = 640;
  const H = 320;
  const visible = (rows || []).filter((c) => !filterVal || String(c[keyName] ?? "—") === String(filterVal));
  const revs = visible.map((c) => Math.max(1000, Number(c.annual_revenue_eur) || 1000));
  const minLog = Math.log(Math.min(...revs, 10_000));
  const maxLog = Math.log(Math.max(...revs, 5_000_000));
  const x = (p) => 46 + Math.min(0.99, Math.max(0.01, Number(p) || 0)) * (W - 66);
  const y = (r) => H - 30 - ((Math.log(Math.max(1000, Number(r) || 1000)) - minLog) / (maxLog - minLog || 1)) * (H - 50);

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="rt-svg">
      <line x1="46" y1={H - 30} x2={W - 20} y2={H - 30} className="rt-axis" />
      <line x1="46" y1="10" x2="46" y2={H - 30} className="rt-axis" />
      <rect
        x={x(threshold)}
        y="10"
        width={Math.max(0, W - 20 - x(threshold))}
        height={H - 40}
        fill="var(--danger)"
        fillOpacity="0.06"
      />
      <line x1={x(threshold)} y1="10" x2={x(threshold)} y2={H - 30} stroke="var(--danger)" strokeDasharray="4 3" />
      <text x={Math.min(W - 110, x(threshold) + 5)} y="22" style={{ fill: "var(--danger)", fontWeight: 600 }}>
        High ≥ {threshold.toFixed(2)}
      </text>
      {[0, 0.25, 0.5, 0.75, 1].map((v) => (
        <text key={v} x={x(v) - 8} y={H - 14}>
          {`${Math.round(v * 100)}%`}
        </text>
      ))}
      <text x={W / 2 - 52} y={H - 1}>
        churn probability →
      </text>
      <text x="4" y="16">
        rev ↑
      </text>
      {visible.map((c) => {
        const keyVal = c[keyName] ?? "—";
        const col = colorOf(keyVal);
        const rev = Number(c.annual_revenue_eur) || 0;
        const r = 3.5 + Math.min(11, Math.sqrt(rev / 50000) * 1.4);
        return (
          <circle
            key={c.customer_id}
            cx={x(c.churn_probability)}
            cy={y(rev)}
            r={r}
            fill={col}
            fillOpacity="0.58"
            stroke={col}
            strokeWidth="1.2"
            style={{ cursor: "pointer" }}
            onClick={() => onPick?.(c.customer_id)}
          >
            <title>{`${c.customer_name} · ${fmtPctInt(c.churn_probability)} · ${fmtEur(rev)}/yr · ${c.top_theme}`}</title>
          </circle>
        );
      })}
    </svg>
  );
}

export function PlantLateChart({ rows }) {
  if (!rows || rows.length === 0) return <div className="rt-sub">No delivery metrics loaded.</div>;
  // Compare avg late rate across plants by highlighting highest spike
  const byPlant = {};
  rows.forEach((r) => {
    const p = r.shipping_plant || "?";
    if (!byPlant[p]) byPlant[p] = { plant: p, maxRate: 0, latestRate: 0, totalLate: 0, totalDel: 0, maxMonth: "" };
    const rate = Number(r.late_delivery_rate) || 0;
    byPlant[p].totalLate += Number(r.late_deliveries) || 0;
    byPlant[p].totalDel += Number(r.deliveries) || 0;
    byPlant[p].latestRate = rate;
    if (rate > byPlant[p].maxRate) {
      byPlant[p].maxRate = rate;
      byPlant[p].maxMonth = String(r.delivery_month || "").slice(0, 7);
    }
  });
  const list = Object.values(byPlant).sort((a, b) => b.maxRate - a.maxRate);
  const maxR = Math.max(...list.map((x) => x.maxRate), 0.1);

  return (
    <div>
      {list.map((item) => {
        const isSpike = item.plant === "P-NL01" || item.maxRate >= 0.25;
        return (
          <HBar
            key={item.plant}
            label={item.plant}
            value={item.maxRate}
            max={maxR}
            color={isSpike ? "var(--danger)" : "var(--c1)"}
            right={`peak ${fmtPctInt(item.maxRate)} (${item.maxMonth.slice(2)})`}
            labelWidth={76}
          />
        );
      })}
    </div>
  );
}
