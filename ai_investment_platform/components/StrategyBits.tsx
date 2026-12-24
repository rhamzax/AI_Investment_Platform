import { signedPct, tone } from "@/lib/format";
import { STATUS_LABEL, type SparkData, type Status } from "@/lib/strategyRows";

export function Chip({ children, strong = false }: { children: React.ReactNode; strong?: boolean }) {
  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-semibold ${
        strong ? "bg-accent text-accent-ink" : "bg-neutral-surface text-ink"
      }`}
    >
      {children}
    </span>
  );
}

export const StatusChip = ({ status }: { status: Status }) => <Chip>{STATUS_LABEL[status]}</Chip>;

// The return as a signed number, with its own arrow. Colour is a second signal only.
export function Return({ value, className = "" }: { value: number | null; className?: string }) {
  if (value === null) return <span className="text-ink-secondary">Not tested yet</span>;
  return <span className={`whitespace-nowrap font-semibold tabular-nums ${tone(value)} ${className}`}>{signedPct(value)}</span>;
}

// Small chart: solid line is the strategy, dashed is SPY, both on one scale.
export function Spark({ data }: { data: SparkData }) {
  const all = [...data.s, ...data.b];
  const min = Math.min(...all);
  const span = Math.max(...all) - min || 1;
  const pts = (v: number[]) =>
    v.map((n, i) => `${((i / (v.length - 1)) * 80).toFixed(1)},${(26 - ((n - min) / span) * 24).toFixed(1)}`).join(" ");
  return (
    <svg viewBox="0 0 80 28" className="h-7 w-[72px] shrink-0" aria-hidden="true">
      <polyline points={pts(data.b)} fill="none" className="stroke-ink" strokeWidth={1.6} strokeDasharray="4 3" />
      <polyline points={pts(data.s)} fill="none" className="stroke-chart-line" strokeWidth={2.2} />
    </svg>
  );
}
