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
        <path d={line("spy")} fill="none" className="stroke-ink" strokeWidth={2.5} strokeDasharray="7 5" />
        <path d={line("strategy")} pathLength={1} fill="none" className="draw stroke-chart-line" strokeWidth={3} strokeLinejoin="round" />
      </svg>
      <figcaption className="grid gap-2">
        <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm" aria-label="Chart key">
          <li className="flex items-center gap-2">
            <svg viewBox="0 0 28 4" className="h-1 w-7" aria-hidden="true">
              <line x1="0" y1="2" x2="28" y2="2" className="stroke-chart-line" strokeWidth={3} />
            </svg>
            <span>
              Strategy <span className="font-semibold tabular-nums">{usd(last.strategy)}</span>
            </span>
          </li>
          <li className="flex items-center gap-2">
            <svg viewBox="0 0 28 4" className="h-1 w-7" aria-hidden="true">
              <line x1="0" y1="2" x2="28" y2="2" className="stroke-ink" strokeWidth={2.5} strokeDasharray="7 5" />
            </svg>
            <span>
              SPY <span className="font-semibold tabular-nums">{usd(last.spy)}</span>
            </span>
          </li>
          <li className="text-ink-secondary">Shaded: held-out dates</li>
        </ul>
        <p className="text-sm text-ink-secondary">{summary}</p>
      </figcaption>
    </figure>
  );
}
