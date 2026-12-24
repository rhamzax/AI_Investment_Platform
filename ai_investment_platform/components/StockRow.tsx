import Link from "next/link";

import { signedPercent, tonePercent, usd2 } from "@/lib/format";

// Round badge with the ticker's letters. Text, not a logo.
export function Badge({ ticker }: { ticker: string }) {
  return (
    <span
      aria-hidden="true"
      className="flex size-10 shrink-0 items-center justify-center rounded-full bg-neutral-surface text-xs font-semibold text-ink-secondary"
    >
      {ticker.slice(0, 3)}
    </span>
  );
}

// Small line of the last closes. Colour is a second signal: the signed change next to it is the first.
function Spark({ values }: { values: number[] }) {
  if (values.length < 2) return null;
  const min = Math.min(...values);
  const span = Math.max(...values) - min || 1;
  const d = values.map((v, k) => `${k ? "L" : "M"}${((k / (values.length - 1)) * 64).toFixed(1)} ${(22 - ((v - min) / span) * 20).toFixed(1)}`).join(" ");
  const up = values[values.length - 1] >= values[0];
  return (
    <svg viewBox="0 0 64 24" className="hidden h-6 w-16 shrink-0 min-[380px]:block" aria-hidden="true">
      <path d={d} fill="none" strokeWidth={2} strokeLinejoin="round" className={up ? "stroke-good" : "stroke-critical"} />
    </svg>
  );
}

export const ROW = "flex min-h-14 items-center gap-3 px-4 py-2 transition-colors hover:bg-card-hover";

export function StockRow({
  ticker,
  name,
  price,
  pct,
  spark,
}: {
  ticker: string;
  name: string;
  price: string | null;
  pct: string | number | null;
  spark?: number[];
}) {
  return (
    <Link href={`/ticker/${encodeURIComponent(ticker)}`} className={ROW}>
      <Badge ticker={ticker} />
      <span className="min-w-0 flex-1">
        <span className="block truncate font-semibold">{name}</span>
        <span className="block text-xs text-ink-secondary">{ticker}</span>
      </span>
      {spark ? <Spark values={spark} /> : null}
      <span className="shrink-0 text-right tabular-nums">
        <span className="block font-semibold">{usd2(price)}</span>
        <span className={`block text-xs ${tonePercent(pct)}`}>{signedPercent(pct)}</span>
      </span>
    </Link>
  );
}
