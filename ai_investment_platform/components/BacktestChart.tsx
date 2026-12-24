"use client";

import { useCallback, useState } from "react";

import type { CurvePoint, TradeRow } from "@/lib/m1Types";
import { day, usd0 as usd } from "@/lib/format";
import { sellReason } from "@/lib/rulesText";
import { useScrub } from "@/lib/useScrub";

const PAD = 8;
const MAX_MARKS = 60; // above this the marks are left out, except those of the picked week
const LABEL_GAP = 14; // least space between two line-end labels, in px

const d10 = (iso: string) => iso.slice(0, 10);
const k = (v: number) => `$${Math.round(v / 1000)}k`;

type Event = { kind: "buy" | "sell"; ticker: string; date: string; reason: string | null };
type Key = "strategy" | "spy" | "qqq" | "hold";

// Lines that differ by more than colour: solid thick, dashed, dotted, dash-dot (the fund bought and held).
const LINES: Record<Key, { name: string; stroke: string; fill: string; width: number; dash?: string }> = {
  strategy: { name: "Strategy", stroke: "stroke-chart-line", fill: "fill-chart-line", width: 3.5 },
  spy: { name: "SPY", stroke: "stroke-ink", fill: "fill-ink", width: 2.5, dash: "8 5" },
  qqq: { name: "QQQ", stroke: "stroke-chart-qqq", fill: "fill-chart-qqq", width: 3, dash: "1 5" },
  hold: { name: "Bought and held", stroke: "stroke-good", fill: "fill-good", width: 2.5, dash: "10 4 2 4" },
};

// Buy: triangle. Sell: square. Shape and colour both differ.
export function Mark({ kind, x = 0, y = 0 }: { kind: Event["kind"]; x?: number; y?: number }) {
  return (
    <path
      transform={`translate(${x} ${y})`}
      d={kind === "buy" ? "M0 -6 L6 5 L-6 5 Z" : "M-5 -5 H5 V5 H-5 Z"}
      className={`stroke-card ${kind === "buy" ? "fill-good" : "fill-critical"}`}
      strokeWidth={1.5}
    />
  );
}

// 1, 2 or 5 times a power of ten, about four steps across the range.
function ticks(min: number, max: number) {
  const raw = (max - min) / 4 || 1;
  const pow = 10 ** Math.floor(Math.log10(raw));
  const step = ([1, 2, 5, 10].find((m) => m * pow >= raw) ?? 10) * pow;
  const out: number[] = [];
  for (let v = Math.ceil(min / step) * step; v <= max; v += step) out.push(v);
  return out;
}

// Push labels apart so none overlap, keeping them inside [lo, hi].
function spread(ys: number[], lo: number, hi: number) {
  const order = ys.map((y, i) => i).sort((a, b) => ys[a] - ys[b]);
  const out = [...ys];
  order.forEach((idx, j) => {
    out[idx] = j === 0 ? Math.max(lo, ys[idx]) : Math.max(ys[idx], out[order[j - 1]] + LABEL_GAP);
  });
  for (let j = order.length - 1; j >= 0; j--) {
    const cap = j === order.length - 1 ? hi : out[order[j + 1]] - LABEL_GAP;
    out[order[j]] = Math.min(out[order[j]], cap);
  }
  return out;
}

// Growth of $100,000: strategy, SPY and (when saved) QQQ, drawn from the stored curve. The held-out dates are shaded.
// Works for any number of points: weekly today, daily later. Values are the stored ones; no return is worked out here.
export function BacktestChart({
  curve,
  splitDate,
  trades = [],
  holdName,
  pick,
}: {
  curve: CurvePoint[];
  splitDate: string;
  trades?: TradeRow[];
  holdName?: string; // Core Position: the fund bought and held, drawn as a fourth line named after it
  pick?: { index: number; set: (i: number) => void }; // the parent owns the picked point (day by day view)
}) {
  const [width, setWidth] = useState(0);
  // Measure the figure so text stays at real size and the height is 300 px on a phone, 420 px on desktop.
  const measure = useCallback((el: HTMLElement | null) => {
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setWidth(Math.round(e.contentRect.width)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const W = width || 360;
  // The svg's CSS height is set from H below, so the drawing always fills its box (no empty bands).
  const H = W < 640 ? 300 : Math.min(560, Math.max(420, Math.round(W * 0.5)));
  // Right gutter: line names start 8 px after the line and the $ labels sit at the far edge. It must hold both.
  const R = W < 640 ? 120 : 136;
  const T = 24;
  const B = 28;
  const { i, props: scrubProps } = useScrub(curve.length, W, PAD, R, pick);

  if (curve.length < 2) {
    return <p className="rounded-2xl border border-line bg-card p-5 text-ink-secondary">There are too few points to draw a chart.</p>;
  }
  const n = curve.length;
  const keys: Key[] = ["strategy", "spy"];
  if (curve.some((p) => p.qqq != null)) keys.push("qqq");
  if (holdName && curve.some((p) => p.hold != null)) keys.push("hold");
  const nameOf = (key: Key) => (key === "hold" ? holdName ?? LINES.hold.name : LINES[key].name);
  const val = (p: CurvePoint, key: Key) => (key === "qqq" ? p.qqq ?? null : key === "hold" ? p.hold ?? null : p[key]);
  const all = curve.flatMap((p) => keys.map((key) => val(p, key)).filter((v): v is number => v != null));
  const min = Math.min(...all);
  const span = Math.max(...all) - min || 1;
  const x = (j: number) => PAD + (j / (n - 1)) * (W - PAD - R);
  const y = (v: number) => T + (1 - (v - min) / span) * (H - T - B);
  // A gap in the saved values breaks the line instead of drawing a false one.
  const line = (key: Key) => {
    let pen = false;
    return curve
      .map((p, j) => {
        const v = val(p, key);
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
  const split = curve.findIndex((p) => p.date >= splitDate);
  const first = curve[0];
  const last = curve[n - 1];

  const p = curve[i];
  const heldOut = split > 0 && i >= split;
  const spanDays = (Date.parse(d10(last.date)) - Date.parse(d10(first.date))) / 864e5 / (n - 1);
  const weekly = spanDays >= 5;
  const when = `${weekly ? "Week ending " : ""}${day(p.date)}`;

  // Line-end labels: the last saved value of each line, spread so they never overlap.
  const ends = keys.map((key) => {
    const lastIdx = curve.map((c) => val(c, key)).reduce<number>((a, v, j) => (v != null ? j : a), 0);
    return { key, j: lastIdx, y: y(val(curve[lastIdx], key) as number) };
  });
  const labelY = spread(ends.map((e) => e.y), T, H - B);

  // Years along the bottom: first saved point of each year, thinned so they never touch.
  const yearAt = curve.flatMap((c, j) => (j === 0 || c.date.slice(0, 4) !== curve[j - 1].date.slice(0, 4) ? [{ j, label: c.date.slice(0, 4) }] : []));
  const every = Math.max(1, Math.ceil(56 / Math.max(1, (W - PAD - R) / Math.max(1, yearAt.length))));
  const years = yearAt.filter((_, m) => m % every === 0).filter((yr) => x(yr.j) > PAD + 14);

  // Every buy and sell, placed on the first saved point on or after its date.
  const events: Event[] = trades.flatMap((t) => [
    { kind: "buy" as const, ticker: t.ticker, date: d10(t.entry_date), reason: null },
    ...(t.exit_date ? [{ kind: "sell" as const, ticker: t.ticker, date: d10(t.exit_date), reason: t.reason }] : []),
  ]);
  const at = (date: string) => {
    const m = curve.findIndex((c) => d10(c.date) >= date);
    return m < 0 ? n - 1 : m;
  };
  const placed = events.map((e) => ({ e, k: at(e.date) }));
  const thisWeek = placed.filter((m) => m.k === i);
  const marks = placed.length > MAX_MARKS ? thisWeek : placed;

  const valueText = `${when}${heldOut ? ", held-out dates" : ""}. ${keys
    .map((key) => `${nameOf(key)} ${val(p, key) == null ? "not saved" : usd(val(p, key) as number)}`)
    .join(". ")}.`;

  const scrub = scrubProps("Backtest chart. Use the arrow keys to pick a date.", valueText);

  const summary =
    `From ${day(first.date)} to ${day(last.date)}, ${holdName ? "the strategy" : "$100,000 in the strategy"} ended at ${usd(last.strategy)}, ` +
    `${holdName ? "" : "in "}SPY at ${usd(last.spy)}${keys.includes("qqq") && last.qqq != null ? ` and in QQQ at ${usd(last.qqq)}` : ""}` +
    `${keys.includes("hold") && last.hold != null ? `, and ${holdName} bought and held at ${usd(last.hold)}` : ""}. ` +
    `The shaded part of the chart is the held-out period.`;

  return (
    <figure ref={measure} className="grid gap-3">
      {/* Fixed height rows, so nothing jumps while the pick moves. */}
      <div className="grid gap-2 text-sm" aria-hidden="true">
        <p className="flex min-h-5 flex-wrap justify-between gap-x-3 text-ink-secondary">
          <span>{when}</span>
          <span>{heldOut ? "held-out dates" : " "}</span>
        </p>
        <div className={`grid gap-3 ${keys.length === 4 ? "grid-cols-2 min-[600px]:grid-cols-4" : keys.length === 3 ? "grid-cols-3" : "grid-cols-2"}`}>
          {keys.map((key) => {
            const v = val(p, key);
            return (
              <div key={key} className="grid min-w-0 gap-0.5">
                <span className="text-ink-secondary">{nameOf(key)}</span>
                <span className="text-base font-semibold tabular-nums min-[600px]:text-lg">{v == null ? "–" : usd(v)}</span>
              </div>
            );
          })}
        </div>
      </div>

      <svg
        viewBox={`0 0 ${W} ${H}`}
        width={W}
        height={H}
        {...scrub}
        className="block w-full rounded-2xl bg-card"
        style={{ ...scrub.style, height: H }}
      >
        {ticks(min, min + span).map((v) => (
          <g key={v}>
            <line x1={PAD} x2={W - R} y1={y(v)} y2={y(v)} className="stroke-line" strokeWidth={1} />
            <text x={W - 4} y={y(v)} textAnchor="end" dominantBaseline="middle" className="fill-ink-secondary text-[11px] tabular-nums">
              {k(v)}
            </text>
          </g>
        ))}
        {split > 0 ? (
          <g>
            <rect x={x(split)} y={0} width={W - R - x(split)} height={H - B} className="fill-neutral-surface" opacity={0.6} />
            <text x={x(split) + 6} y={14} className="fill-ink-secondary text-[11px]">
              Held out
            </text>
          </g>
        ) : null}
        {years.map((yr) => (
          <text key={yr.j} x={x(yr.j)} y={H - 8} textAnchor="middle" className="fill-ink-secondary text-[11px] tabular-nums">
            {yr.label}
          </text>
        ))}
        {[...keys].reverse().map((key) => (
          <path
            key={key}
            d={line(key)}
            pathLength={key === "strategy" ? 1 : undefined}
            fill="none"
            className={`${LINES[key].stroke} ${key === "strategy" ? "draw" : ""}`}
            strokeWidth={LINES[key].width}
            strokeDasharray={LINES[key].dash}
            strokeLinecap={key === "qqq" ? "round" : undefined}
            strokeLinejoin="round"
          />
        ))}
        {ends.map((e, m) => (
          <text key={e.key} x={x(e.j) + 8} y={labelY[m]} dominantBaseline="middle" className={`${LINES[e.key].fill} text-xs font-semibold`}>
            {nameOf(e.key)}
          </text>
        ))}
        {marks.map(({ e, k: pos }, j) => (
          <Mark key={j} kind={e.kind} x={x(pos)} y={y(curve[pos].strategy)} />
        ))}
        <line x1={x(i)} x2={x(i)} y1={0} y2={H - B} className="stroke-ink-secondary" strokeWidth={1.5} />
        {keys.map((key) => {
          const v = val(p, key);
          return v == null ? null : (
            <circle key={key} cx={x(i)} cy={y(v)} r={5} className={`fill-card ${LINES[key].stroke}`} strokeWidth={3} />
          );
        })}
      </svg>

      <figcaption className="grid gap-2">
        <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-ink-secondary" aria-label="Chart key">
          {keys.map((key) => (
            <li key={key} className="flex items-center gap-2">
              <svg viewBox="0 0 28 6" className="h-1.5 w-7 shrink-0" aria-hidden="true">
                <line
                  x1="2"
                  y1="3"
                  x2="26"
                  y2="3"
                  className={LINES[key].stroke}
                  strokeWidth={LINES[key].width}
                  strokeDasharray={LINES[key].dash}
                  strokeLinecap={key === "qqq" ? "round" : undefined}
                />
              </svg>
              {nameOf(key)}
            </li>
          ))}
          {(["buy", "sell"] as const).map((kind) => (
            <li key={kind} className="flex items-center gap-2">
              <svg viewBox="-8 -8 16 16" className="h-4 w-4" aria-hidden="true">
                <Mark kind={kind} />
              </svg>
              {kind === "buy" ? "Bought" : "Sold"}
            </li>
          ))}
          <li>Shaded: held-out dates</li>
        </ul>
        {placed.length > MAX_MARKS ? (
          <p className="text-sm text-ink-secondary">There are too many trades to mark them all. Only this week&rsquo;s are marked.</p>
        ) : null}
        <div className="text-sm">
          <h3 className="font-semibold">{weekly ? "Week ending" : "On"} {day(p.date)}</h3>
          {thisWeek.length > 0 ? (
            <ul className="mt-1 grid gap-1">
              {thisWeek.map(({ e }, j) => (
                <li key={j}>
                  {/* ticker and reason are text from the backtester: plain text only */}
                  {e.kind === "buy" ? "Bought" : "Sold"} {e.ticker}
                  {e.reason ? sellReason(e.reason).replace(/^Sold /, " ").replace(/^(?! )/, " · ") : ""}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-1 text-ink-secondary">{weekly ? "No trades this week" : "No trades this day"}</p>
          )}
        </div>
        <p className="text-sm text-ink-secondary">{summary}</p>
      </figcaption>
    </figure>
  );
}
