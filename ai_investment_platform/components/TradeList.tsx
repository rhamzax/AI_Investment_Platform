"use client";

import { useState } from "react";

import { day, signedPct, tone } from "@/lib/format";
import type { TradeRow } from "@/lib/m1Types";
import { sellReason } from "@/lib/rulesText";

const FIRST = 10;

function Group({ title, trades, open }: { title: string; trades: TradeRow[]; open: boolean }) {
  const [all, setAll] = useState(false);
  const shown = all ? trades : trades.slice(0, FIRST);
  const dates = (t: TradeRow) => (open ? `Bought ${day(t.entry_date)}` : `${day(t.entry_date)} to ${day(t.exit_date!)}`);
  return (
    <section aria-label={title} className="grid gap-3">
      <h3 className="text-base font-semibold">{title}</h3>
      <table className="hidden w-full border-collapse text-start min-[900px]:table">
        <caption className="sr-only">{title}</caption>
        <thead>
          <tr className="border-b border-line text-sm text-ink-secondary">
            <th scope="col" className="py-2 pe-4 text-start font-semibold">Stock</th>
            <th scope="col" className="py-2 pe-4 text-start font-semibold">{open ? "Bought" : "Bought to sold"}</th>
            {open ? null : <th scope="col" className="py-2 pe-4 text-start font-semibold">Why it sold</th>}
            <th scope="col" className="py-2 text-end font-semibold">{open ? "Return so far" : "Return"}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {shown.map((t, i) => (
            <tr key={i}>
              <th scope="row" className="py-3 pe-4 text-start font-semibold">{t.ticker}</th>
              <td className="pe-4">{open ? day(t.entry_date) : dates(t)}</td>
              {open ? null : <td className="pe-4">{sellReason(t.reason)}</td>}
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
            <span className="text-sm text-ink-secondary">{dates(t)}{open ? ", return so far" : ""}</span>
            {open ? null : <span className="col-span-2 text-sm text-ink-secondary">{sellReason(t.reason)}</span>}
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
          {all ? "Show fewer" : `Show all ${trades.length}`}
        </button>
      ) : null}
    </section>
  );
}

export function TradeList({ trades, warnings = [] }: { trades: TradeRow[]; warnings?: string[] | null }) {
  if (trades.length === 0) {
    // Results saved before open positions were listed carry the warning but no rows.
    return (warnings ?? []).some((w) => /still open/i.test(w)) ? (
      <p className="text-ink-secondary">Nothing was sold. The positions were still held when the test ended.</p>
    ) : (
      <p className="text-ink-secondary">The test made no trades.</p>
    );
  }
  const held = trades.filter((t) => t.exit_date === null);
  const sold = trades.filter((t) => t.exit_date !== null);
  return (
    <div className="grid gap-6">
      {held.length > 0 ? <Group title="Still held when the test ended" trades={held} open /> : null}
      {sold.length > 0 ? <Group title="Sold" trades={sold} open={false} /> : null}
    </div>
  );
}
