import { day } from "@/lib/format";
import type { CurvePoint } from "@/lib/m1Types";

const W = 640;
const H = 240;
const PAD = 8;

const usd = (v: number) => `$${v.toLocaleString("en-US", { maximumFractionDigits: 0 })}`;

// Growth of $100,000 for A (solid), B (long dashes) and SPY (short dashes). The caller checks both curves share their dates.
export function CompareChart({ a, b }: { a: CurvePoint[]; b: CurvePoint[] }) {
  const all = [...a.flatMap((p) => [p.strategy, p.spy]), ...b.map((p) => p.strategy)];
  const min = Math.min(...all);
  const span = Math.max(...all) - min || 1;
  const x = (i: number) => PAD + (i / (a.length - 1)) * (W - 2 * PAD);
  const y = (v: number) => H - PAD - ((v - min) / span) * (H - 2 * PAD);
  const line = (c: CurvePoint[], key: "strategy" | "spy") =>
    c.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(p[key]).toFixed(1)}`).join(" ");
  const last = (c: CurvePoint[]) => c[c.length - 1];
  const summary =
    `From ${day(a[0].date)} to ${day(last(a).date)}, $100,000 ended at ${usd(last(a).strategy)} for A, ` +
    `${usd(last(b).strategy)} for B and ${usd(last(a).spy)} for SPY. The numbers are in the table.`;

  return (
    <figure className="grid gap-3">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={summary} className="h-auto w-full rounded-2xl bg-card">
        <path d={line(a, "spy")} fill="none" className="stroke-ink-secondary" strokeWidth={2} strokeDasharray="3 4" />
        <path d={line(b, "strategy")} fill="none" className="stroke-accent" strokeWidth={3} strokeDasharray="9 5" />
        <path d={line(a, "strategy")} fill="none" className="stroke-ink" strokeWidth={3} strokeLinejoin="round" />
      </svg>
      <figcaption>
        <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-ink-secondary" aria-label="Chart key">
          <li>Solid line: A</li>
          <li>Long dashes: B</li>
          <li>Short dashes: SPY</li>
        </ul>
      </figcaption>
    </figure>
  );
}
