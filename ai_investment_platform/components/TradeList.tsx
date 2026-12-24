"use client";

import { useState } from "react";

import { day, signedPct, tone } from "@/lib/format";
import type { TradeRow } from "@/lib/m1Types";
import { sellReason } from "@/lib/rulesText";

const FIRST = 10;

export function TradeList({ trades }: { trades: TradeRow[] }) {
  const [all, setAll] = useState(false);
  if (trades.length === 0) return <p className="text-ink-secondary">The test made no trades.</p>;
  const shown = all ? trades : trades.slice(0, FIRST);
  return (
    <div className="grid gap-3">
      <table className="hidden w-full border-collapse text-start min-[900px]:table">
        <caption className="sr-only">Trades</caption>
        <thead>
          <tr className="border-b border-line text-sm text-ink-secondary">
            <th scope="col" className="py-2 pe-4 text-start font-semibold">Stock</th>
            <th scope="col" className="py-2 pe-4 text-start font-semibold">Bought to sold</th>
            <th scope="col" className="py-2 pe-4 text-start font-semibold">Why it sold</th>
            <th scope="col" className="py-2 text-end font-semibold">Return</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {shown.map((t, i) => (
            <tr key={i}>
              <th scope="row" className="py-3 pe-4 text-start font-semibold">{t.ticker}</th>
              <td className="pe-4">{day(t.entry_date)} to {day(t.exit_date)}</td>
              <td className="pe-4">{sellReason(t.reason)}</td>
              <td className={`text-end font-semibold tabular-nums ${tone(t.return)}`}>{signedPct(t.return)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <ul className="divide-y divide-line min-[900px]:hidden">
        {shown.map((t, i) => (
          <li key={i} className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 py-3">
            <span className="font-semibold">{t.ticker}</span>
            <span className={`text-end font-semibold tabular-nums ${tone(t.return)}`}>{signedPct(t.return)}</span>
            <span className="text-sm text-ink-secondary">
              {day(t.entry_date)} to {day(t.exit_date)}
            </span>
            <span className="col-span-2 text-sm text-ink-secondary">{sellReason(t.reason)}</span>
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
