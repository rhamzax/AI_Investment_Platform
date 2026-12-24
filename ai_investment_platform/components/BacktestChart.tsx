import type { CurvePoint } from "@/lib/m1Types";
import { day } from "@/lib/format";

const W = 640;
const H = 240;
const PAD = 8;

const usd = (v: number) => `$${v.toLocaleString("en-US", { maximumFractionDigits: 0 })}`;

// Growth of $100,000, strategy against SPY, drawn from the stored curve. The held-out dates are shaded.
export function BacktestChart({ curve, splitDate }: { curve: CurvePoint[]; splitDate: string }) {
  if (curve.length < 2) {
    return <p className="rounded-2xl border border-line bg-card p-5 text-ink-secondary">There are too few points to draw a chart.</p>;
  }
  const all = curve.flatMap((p) => [p.strategy, p.spy]);
  const min = Math.min(...all);
  const span = Math.max(...all) - min || 1;
  const x = (i: number) => PAD + (i / (curve.length - 1)) * (W - 2 * PAD);
  const y = (v: number) => H - PAD - ((v - min) / span) * (H - 2 * PAD);
  const line = (key: "strategy" | "spy") =>
    curve.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(p[key]).toFixed(1)}`).join(" ");
  const split = curve.findIndex((p) => p.date >= splitDate);
  const first = curve[0];
  const last = curve[curve.length - 1];

  const summary =
    `From ${day(first.date)} to ${day(last.date)}, $100,000 in the strategy ended at ${usd(last.strategy)} ` +
    `and $100,000 in SPY ended at ${usd(last.spy)}. The shaded part of the chart is the held-out period.`;

  return (
    <figure className="grid gap-3">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={summary} className="h-auto w-full rounded-2xl bg-card">
        {split > 0 ? (
          <rect x={x(split)} y={0} width={W - x(split)} height={H} className="fill-neutral-surface" />
        ) : null}
        <path d={line("spy")} fill="none" className="stroke-ink-secondary" strokeWidth={2} strokeDasharray="6 5" />
        <path d={line("strategy")} pathLength={1} fill="none" className="draw stroke-chart-line" strokeWidth={3} strokeLinejoin="round" />
      </svg>
      <figcaption className="grid gap-2">
        <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-ink-secondary" aria-label="Chart key">
          <li>Solid line: strategy</li>
          <li>Dashed line: SPY</li>
          <li>Shaded: held-out dates</li>
        </ul>
        <p className="text-sm text-ink-secondary">{summary}</p>
      </figcaption>
    </figure>
  );
}
