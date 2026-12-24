"use client";

import { Mark } from "@/components/BacktestChart";
import { day, plainNumber, usd2 } from "@/lib/format";
import type { StockSeries } from "@/lib/inspect";
import { useScrub } from "@/lib/useScrub";

const PAD = 8;
const R = 8;
const T = 20;
const GAP = 26; // room for each panel's name
const PRICE_H = 170;
const PANEL_H = 90;
const LINE_STYLE = ["stroke-ink-secondary", "stroke-accent", "stroke-chart-qqq"];

const span = (vals: (number | null)[]) => {
  const v = vals.filter((x): x is number => x != null);
  const lo = Math.min(...v);
  const hi = Math.max(...v);
  return { lo, hi: hi === lo ? lo + 1 : hi };
};

// One stock: its close, the lines drawn on the price, and each number a rule reads below it, with the trades.
// All values are the backtester's. `dates` and `sel` are the main chart's, so both charts show the same day.
export function StockChart({ s, dates, sel, onPick, width }: { s: StockSeries; dates: string[]; sel: number; onPick: (i: number) => void; width: number }) {
  const W = width || 360;
  const n = s.dates.length;
  const panels = Object.entries(s.panels);
  const H = T + PRICE_H + panels.length * (PANEL_H + GAP) + 8;
  const at = Math.max(0, s.dates.indexOf(dates[sel]));
  const { i, props } = useScrub(n, W, PAD, R, {
    index: at,
    set: (j) => {
      const k = dates.indexOf(s.dates[j]);
      if (k >= 0) onPick(k);
    },
  });
  const x = (j: number) => PAD + (j / Math.max(1, n - 1)) * (W - PAD - R);
  const path = (vals: (number | null)[], y: (v: number) => number) => {
    let pen = false;
    return vals
      .map((v, j) => {
        if (v == null) {
          pen = false;
          return "";
        }
        const seg = `${pen ? "L" : "M"}${x(j).toFixed(1)} ${y(v).toFixed(1)}`;
        pen = true;
        return seg;
      })
      .join(" ");
  };

  const priced = [s.close, ...Object.values(s.lines)].flat();
  const { lo, hi } = span([...priced, ...s.markers.map((m) => m.price)]);
  const yPrice = (v: number) => T + (1 - (v - lo) / (hi - lo)) * (PRICE_H - 8);
  const lines = Object.entries(s.lines);

  const readout = [
    `${s.ticker} ${s.close[i] == null ? "no price this day" : usd2(s.close[i])}`,
    ...lines.map(([name, v]) => `${name} ${v[i] == null ? "–" : plainNumber(v[i])}`),
    ...panels.map(([name, v]) => `${name} ${v[i] == null ? "–" : plainNumber(v[i])}`),
  ];
  const scrub = props(`${s.ticker} chart. Use the arrow keys to pick a date.`, `${day(s.dates[i])}. ${readout.join(". ")}.`);
  const marks = s.markers.flatMap((m) => {
    const j = s.dates.indexOf(m.date);
    return j < 0 ? [] : [{ m, j }];
  });

  return (
    <figure className="grid gap-3">
      <p className="text-sm tabular-nums text-ink-secondary" aria-hidden="true">
        {day(s.dates[i])} · {readout.join(" · ")}
      </p>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        width={W}
        height={H}
        {...scrub}
        className="block w-full rounded-2xl bg-card"
        style={{ ...scrub.style, height: H }}
      >
        <text x={PAD + 2} y={14} className="fill-ink-secondary text-[11px]">
          {s.ticker} closing price, {usd2(lo)} to {usd2(hi)}
        </text>
        <path d={path(s.close, yPrice)} fill="none" className="stroke-chart-line" strokeWidth={2.5} strokeLinejoin="round" />
        {lines.map(([name, v], k) => (
          <path key={name} d={path(v, yPrice)} fill="none" className={LINE_STYLE[k % LINE_STYLE.length]} strokeWidth={2} strokeDasharray={k % 2 ? "2 4" : "7 4"} />
        ))}
        {marks.map(({ m, j }, k) => (
          <Mark key={k} kind={m.side} x={x(j)} y={yPrice(m.price)} />
        ))}
        {panels.map(([name, v], p) => {
          const top = T + PRICE_H + GAP + p * (PANEL_H + GAP);
          const levels = s.levels.filter((l) => l.panel === name);
          const { lo: a, hi: b } = span([...v, ...levels.map((l) => l.value)]);
          const y = (val: number) => top + (1 - (val - a) / (b - a)) * PANEL_H;
          return (
            <g key={name}>
              <text x={PAD + 2} y={top - 8} className="fill-ink-secondary text-[11px]">
                {name}
              </text>
              <rect x={PAD} y={top} width={W - PAD - R} height={PANEL_H} className="fill-none stroke-line" />
              {levels.map((l, k) => (
                <g key={k}>
                  <line x1={PAD} x2={W - R} y1={y(l.value)} y2={y(l.value)} className="stroke-ink-secondary" strokeDasharray="4 4" />
                  <text x={W - R - 4} y={y(l.value) - 4} textAnchor="end" className="fill-ink-secondary text-[11px]">
                    {l.label}
                  </text>
                </g>
              ))}
              <path d={path(v, y)} fill="none" className="stroke-ink" strokeWidth={1.75} strokeLinejoin="round" />
              {v[i] != null ? <circle cx={x(i)} cy={y(v[i] as number)} r={4.5} className="fill-card stroke-ink" strokeWidth={2.5} /> : null}
            </g>
          );
        })}
        <line x1={x(i)} x2={x(i)} y1={T - 6} y2={H - 4} className="stroke-ink-secondary" strokeWidth={1.5} />
        {s.close[i] != null ? <circle cx={x(i)} cy={yPrice(s.close[i] as number)} r={5} className="fill-card stroke-chart-line" strokeWidth={3} /> : null}
      </svg>
      <figcaption className="text-sm text-ink-secondary">
        <ul className="flex flex-wrap gap-x-5 gap-y-1" aria-label="Chart key">
          {lines.map(([name], k) => (
            <li key={name} className="flex items-center gap-2">
              <svg viewBox="0 0 28 6" className="h-1.5 w-7" aria-hidden="true">
                <line x1="2" y1="3" x2="26" y2="3" className={LINE_STYLE[k % LINE_STYLE.length]} strokeWidth={2} strokeDasharray={k % 2 ? "2 4" : "7 4"} />
              </svg>
              {name}
            </li>
          ))}
          {(["buy", "sell"] as const).map((kind) => (
            <li key={kind} className="flex items-center gap-2">
              <svg viewBox="-8 -8 16 16" className="h-4 w-4" aria-hidden="true">
                <Mark kind={kind} />
              </svg>
              {kind === "buy" ? "Bought" : "Sold"}, at the price after cost
            </li>
          ))}
        </ul>
      </figcaption>
    </figure>
  );
}
