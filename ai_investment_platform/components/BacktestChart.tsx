"use client";

import { useState } from "react";

import type { CurvePoint, TradeRow } from "@/lib/m1Types";
import { day, signedPct, signedPoints } from "@/lib/format";
import { sellReason } from "@/lib/rulesText";

const W = 640;
const H = 240;
const PAD = 8;
const START = 100_000; // every test starts here (START_CASH in backend/backtest)
const MAX_MARKS = 60; // above this the marks are left out, except those of the picked week

const usd = (v: number) => `$${v.toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
const d10 = (iso: string) => iso.slice(0, 10);

type Event = { kind: "buy" | "sell"; ticker: string; date: string; reason: string | null };

// Buy: triangle. Sell: square. Shape and colour both differ.
function Mark({ kind, x = 0, y = 0 }: { kind: Event["kind"]; x?: number; y?: number }) {
  return (
    <path
      transform={`translate(${x} ${y})`}
      d={kind === "buy" ? "M0 -6 L6 5 L-6 5 Z" : "M-5 -5 H5 V5 H-5 Z"}
      className={`stroke-card ${kind === "buy" ? "fill-good" : "fill-critical"}`}
      strokeWidth={1.5}
    />
  );
}

// Growth of $100,000, strategy against SPY, drawn from the stored curve. The held-out dates are shaded.
// Works for any number of points: weekly today, daily later.
export function BacktestChart({
  curve,
  splitDate,
  trades = [],
}: {
  curve: CurvePoint[];
  splitDate: string;
  trades?: TradeRow[];
}) {
  const [picked, setPicked] = useState<number | null>(null);

  if (curve.length < 2) {
    return <p className="rounded-2xl border border-line bg-card p-5 text-ink-secondary">There are too few points to draw a chart.</p>;
  }
  const n = curve.length;
  const all = curve.flatMap((p) => [p.strategy, p.spy]);
  const min = Math.min(...all);
  const span = Math.max(...all) - min || 1;
  const x = (i: number) => PAD + (i / (n - 1)) * (W - 2 * PAD);
  const y = (v: number) => H - PAD - ((v - min) / span) * (H - 2 * PAD);
  const line = (key: "strategy" | "spy") =>
    curve.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(p[key]).toFixed(1)}`).join(" ");
  const split = curve.findIndex((p) => p.date >= splitDate);
  const first = curve[0];
  const last = curve[n - 1];

  const i = picked ?? n - 1;
  const p = curve[i];
  const heldOut = split > 0 && i >= split;
  const spanDays = (Date.parse(d10(last.date)) - Date.parse(d10(first.date))) / 864e5 / (n - 1);
  const weekly = spanDays >= 5;
  const when = `${weekly ? "Week ending " : ""}${day(p.date)}`;
  const retS = p.strategy / START - 1;
  const retSpy = p.spy / START - 1;
  const gap = (retS - retSpy) * 100;

  // Every buy and sell, placed on the first saved point on or after its date.
  const events: Event[] = trades.flatMap((t) => [
    { kind: "buy" as const, ticker: t.ticker, date: d10(t.entry_date), reason: null },
    ...(t.exit_date ? [{ kind: "sell" as const, ticker: t.ticker, date: d10(t.exit_date), reason: t.reason }] : []),
  ]);
  const at = (date: string) => {
    const k = curve.findIndex((c) => d10(c.date) >= date);
    return k < 0 ? n - 1 : k;
  };
  const placed = events.map((e) => ({ e, k: at(e.date) }));
  const thisWeek = placed.filter((m) => m.k === i);
  const marks = placed.length > MAX_MARKS ? thisWeek : placed;

  const valueText = `${when}${heldOut ? ", held-out dates" : ""}. Strategy ${usd(p.strategy)}, ${signedPct(retS)}. SPY ${usd(p.spy)}, ${signedPct(retSpy)}.`;

  const go = (k: number) => setPicked(Math.max(0, Math.min(n - 1, k)));
  const fromPointer = (ev: React.PointerEvent<SVGSVGElement>) => {
    const r = ev.currentTarget.getBoundingClientRect();
    go(Math.round((((ev.clientX - r.left) / r.width) * W - PAD) / (W - 2 * PAD) * (n - 1)));
  };
  const onKey = (ev: React.KeyboardEvent) => {
    const next: Record<string, number> = { ArrowLeft: i - 1, ArrowDown: i - 1, ArrowRight: i + 1, ArrowUp: i + 1, Home: 0, End: n - 1 };
    if (ev.key === "Escape") setPicked(null);
    else if (ev.key in next) go(next[ev.key]);
    else return;
    ev.preventDefault();
  };

  const summary =
    `From ${day(first.date)} to ${day(last.date)}, $100,000 in the strategy ended at ${usd(last.strategy)} ` +
    `and $100,000 in SPY ended at ${usd(last.spy)}. The shaded part of the chart is the held-out period.`;

  return (
    <figure className="grid gap-3">
      {/* Fixed height rows, so nothing jumps while the pick moves. */}
      <div className="grid gap-2 text-sm" aria-hidden="true">
        <p className="flex min-h-5 flex-wrap justify-between gap-x-3 text-ink-secondary">
          <span>{when}</span>
          <span>{heldOut ? "held-out dates" : " "}</span>
        </p>
        <div className="grid grid-cols-2 gap-3">
          <div className="grid gap-0.5">
            <span className="flex items-center gap-2 text-ink-secondary">
              <svg viewBox="0 0 28 4" className="h-1 w-7 shrink-0">
                <line x1="0" y1="2" x2="28" y2="2" className="stroke-chart-line" strokeWidth={3} />
              </svg>
              Strategy
            </span>
            <span className="text-lg font-semibold tabular-nums">{usd(p.strategy)}</span>
            <span className="tabular-nums">{signedPct(retS)}</span>
          </div>
          <div className="grid gap-0.5">
            <span className="flex items-center gap-2 text-ink-secondary">
              <svg viewBox="0 0 28 4" className="h-1 w-7 shrink-0">
                <line x1="0" y1="2" x2="28" y2="2" className="stroke-ink" strokeWidth={2.5} strokeDasharray="7 5" />
              </svg>
              SPY
            </span>
            <span className="text-lg font-semibold tabular-nums">{usd(p.spy)}</span>
            <span className="tabular-nums">{signedPct(retSpy)}</span>
          </div>
        </div>
        <p className="min-h-5 tabular-nums">Against SPY: {signedPoints(gap)}</p>
      </div>

      <svg
        viewBox={`0 0 ${W} ${H}`}
        role="slider"
        tabIndex={0}
        aria-label="Backtest chart. Use the arrow keys to pick a date."
        aria-valuemin={0}
        aria-valuemax={n - 1}
        aria-valuenow={i}
        aria-valuetext={valueText}
        onKeyDown={onKey}
        onPointerDown={(ev) => {
          ev.currentTarget.setPointerCapture(ev.pointerId);
          fromPointer(ev);
        }}
        onPointerMove={(ev) => {
          if (ev.pointerType === "mouse" || ev.buttons) fromPointer(ev);
        }}
        onPointerLeave={(ev) => {
          if (ev.pointerType === "mouse" && !ev.buttons) setPicked(null);
        }}
        style={{ touchAction: "pan-y" }}
        className="h-auto w-full rounded-2xl bg-card"
      >
        {split > 0 ? (
          <rect x={x(split)} y={0} width={W - x(split)} height={H} className="fill-neutral-surface" />
        ) : null}
        <path d={line("spy")} fill="none" className="stroke-ink" strokeWidth={2.5} strokeDasharray="7 5" />
        <path d={line("strategy")} pathLength={1} fill="none" className="draw stroke-chart-line" strokeWidth={3} strokeLinejoin="round" />
        {marks.map(({ e, k }, j) => (
          <Mark key={j} kind={e.kind} x={x(k)} y={y(curve[k].strategy)} />
        ))}
        <line x1={x(i)} x2={x(i)} y1={0} y2={H} className="stroke-ink-secondary" strokeWidth={1.5} />
        <circle cx={x(i)} cy={y(p.spy)} r={5} className="fill-card stroke-ink" strokeWidth={2.5} />
        <circle cx={x(i)} cy={y(p.strategy)} r={5} className="fill-card stroke-chart-line" strokeWidth={3} />
      </svg>

      <figcaption className="grid gap-2">
        <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-ink-secondary" aria-label="Chart key">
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
