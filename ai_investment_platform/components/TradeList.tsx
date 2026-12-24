"use client";

import { useState } from "react";

import { day, signedPct, tone } from "@/lib/format";
import type { TradeRow } from "@/lib/m1Types";

const FIRST = 10;

export function TradeList({ trades }: { trades: TradeRow[] }) {
  const [all, setAll] = useState(false);
  if (trades.length === 0) return <p className="text-ink-secondary">The test made no trades.</p>;
  const shown = all ? trades : trades.slice(0, FIRST);
  return (
    <div className="grid gap-3">
      <ul className="divide-y divide-line">
        {shown.map((t, i) => (
          <li key={i} className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 py-3">
            <span className="font-semibold">{t.ticker}</span>
            <span className={`text-end font-semibold tabular-nums ${tone(t.return)}`}>{signedPct(t.return)}</span>
            <span className="text-sm text-ink-secondary">
              {day(t.entry_date)} to {day(t.exit_date)}
            </span>
            <span className="col-span-2 text-sm text-ink-secondary">{t.reason}</span>
          </li>
        ))}
      </ul>
      {trades.length > FIRST ? (
        <button
          type="button"
          aria-expanded={all}
          onClick={() => setAll(!all)}
          className="min-h-11 justify-self-start rounded-full px-1 font-semibold underline underline-offset-4"
        >
          {all ? "Show fewer trades" : `Show all ${trades.length} trades`}
        </button>
      ) : null}
    </div>
  );
}
