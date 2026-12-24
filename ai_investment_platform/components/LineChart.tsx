"use client";

import { clock, day, usd2 } from "@/lib/format";
import { useScrub } from "@/lib/useScrub";

const W = 640;
const H = 220;
const PAD = 8;

export type LinePoint = { date: string; value: number; spy?: number };

// One line (a stock's closes) or two (account value against SPY). Drag, tap or use the arrow keys to read a date.
// The same drag code as the backtest chart. `tone` colours a single line only: the signed change sits beside it.
export function LineChart({ points, label, tone = "neutral" }: { points: LinePoint[]; label: string; tone?: "good" | "critical" | "neutral" }) {
  const n = points.length;
  const { i, props } = useScrub(n, W, PAD);
  if (n < 2) return <p className="rounded-2xl bg-card p-5 text-ink-secondary">There are too few days to draw a chart yet.</p>;

  const two = points.some((p) => p.spy != null);
  const all = points.flatMap((p) => (p.spy != null ? [p.value, p.spy] : [p.value]));
  const min = Math.min(...all);
  const span = Math.max(...all) - min || 1;
  const x = (k: number) => PAD + (k / (n - 1)) * (W - 2 * PAD);
  const y = (v: number) => H - PAD - ((v - min) / span) * (H - 2 * PAD);
  const path = (key: "value" | "spy") =>
    points.map((p, k) => `${k ? "L" : "M"}${x(k).toFixed(1)} ${y(p[key] ?? p.value).toFixed(1)}`).join(" ");
  const p = points[i];
  const lineClass = two ? "stroke-chart-line" : tone === "good" ? "stroke-good" : tone === "critical" ? "stroke-critical" : "stroke-chart-line";
  const when = p.date.length > 10 ? clock(p.date) : day(p.date); // a time (1D) or a date
  const text = `${when}: ${usd2(p.value)}${p.spy != null ? `. SPY ${usd2(p.spy)}` : ""}`;

  return (
    <figure className="grid gap-2">
      {/* Fixed height, so nothing jumps while the pick moves. */}
      <p className="flex min-h-5 flex-wrap gap-x-4 text-sm tabular-nums text-ink-secondary" aria-hidden="true">
        <span>{when}</span>
        <span className="text-ink">{two ? "Account " : ""}{usd2(p.value)}</span>
        {p.spy != null ? <span className="text-ink">SPY {usd2(p.spy)}</span> : null}
      </p>
      <svg viewBox={`0 0 ${W} ${H}`} {...props(`${label}. Use the arrow keys to pick a date.`, text)} className="h-auto w-full rounded-2xl bg-card">
        {two ? <path d={path("spy")} fill="none" className="stroke-ink" strokeWidth={2.5} strokeDasharray="7 5" /> : null}
        <path d={path("value")} pathLength={1} fill="none" className={`draw ${lineClass}`} strokeWidth={3} strokeLinejoin="round" />
        <line x1={x(i)} x2={x(i)} y1={0} y2={H} className="stroke-ink-secondary" strokeWidth={1.5} />
        {p.spy != null ? <circle cx={x(i)} cy={y(p.spy)} r={5} className="fill-card stroke-ink" strokeWidth={2.5} /> : null}
        <circle cx={x(i)} cy={y(p.value)} r={5} className={`fill-card ${lineClass}`} strokeWidth={3} />
      </svg>
      {two ? (
        <figcaption className="flex flex-wrap gap-x-5 text-sm text-ink-secondary">
          <span>Solid line: your account</span>
          <span>Dashed line: SPY, same start</span>
        </figcaption>
      ) : null}
    </figure>
  );
}
