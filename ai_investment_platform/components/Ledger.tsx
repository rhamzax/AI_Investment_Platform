"use client";

import { useState } from "react";

import { LoadError, Loading } from "@/components/Notices";
import { NextOrders } from "@/components/NextOrders";
import { day, plainNumber, usd2 } from "@/lib/format";
import type { Ledger as LedgerData, LedgerRow } from "@/lib/m1Types";
import { useApi } from "@/lib/useApi";

const LAST = 20;
const H2 = "text-base font-semibold";

function Table({ rows }: { rows: LedgerRow[] }) {
  const [all, setAll] = useState(false);
  const shown = all ? rows : rows.slice(-LAST);
  const th = "px-3 py-2 text-end font-semibold";
  const td = "px-3 py-3 text-end align-top";
  return (
    <div className="grid gap-3">
      {/* Scrolls sideways on a phone. It takes focus so the keyboard can scroll it. */}
      <div
        role="region"
        tabIndex={0}
        aria-label="Daily log of orders. Scrolls sideways."
        className="overflow-x-auto overscroll-x-contain rounded-2xl border border-line focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
      >
        <table className="w-full min-w-[46rem] border-collapse text-start tabular-nums">
          <caption className="sr-only">Every order that was filled, with the balance price, cash reserve and income taken after it</caption>
          <thead>
            <tr className="border-b border-line text-ink-secondary">
              <th scope="col" className="sticky start-0 z-[1] bg-page px-3 py-2 text-start font-semibold">Date</th>
              <th scope="col" className={`${th} text-start`}>Order</th>
              <th scope="col" className={th}>Shares</th>
              <th scope="col" className={th}>Price</th>
              <th scope="col" className={th}>Balance price</th>
              <th scope="col" className={th}>Held</th>
              <th scope="col" className={th}>Reserve</th>
              <th scope="col" className={th}>Income taken</th>
              <th scope="col" className={th}>Income so far</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {shown.map((r, i) => (
              <tr key={`${r.date}-${i}`}>
                <th scope="row" className="sticky start-0 z-[1] bg-page px-3 py-3 text-start align-top font-semibold whitespace-nowrap">
                  {day(r.date)}
                </th>
                <td className={`${td} text-start`}>
                  {r.side === "buy" ? "Bought" : "Sold"}
                  {r.both ? <span className="block text-sm text-ink-secondary">Both limits reached</span> : null}
                </td>
                <td className={td}>{plainNumber(r.shares)}</td>
                <td className={td}>
                  {usd2(r.price)}
                  <span className="block text-sm text-ink-secondary">{r.at === "open" || r.limit == null ? "At the open" : `Limit ${usd2(r.limit)}`}</span>
                </td>
                <td className={td}>{usd2(r.e)}</td>
                <td className={td}>{plainNumber(r.held)}</td>
                <td className={td}>{usd2(r.reserve)}</td>
                <td className={td}>{usd2(r.income)}</td>
                <td className={td}>{usd2(r.income_total)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length > LAST ? (
        <button
          type="button"
          aria-expanded={all}
          onClick={() => setAll(!all)}
          className="min-h-11 justify-self-start rounded-full px-1 font-semibold underline underline-offset-4"
        >
          {all ? `Show the latest ${LAST}` : `Show all ${rows.length}`}
        </button>
      ) : null}
      {!all && rows.length > LAST ? <p className="text-sm text-ink-secondary">Showing the latest {LAST} of {rows.length} orders.</p> : null}
    </div>
  );
}

// Reads the saved daily record of a finished Core Position test. Every number is the stored one.
export function Ledger({ testId }: { testId: string }) {
  const { data, error, loading, reload } = useApi<LedgerData>(`/backtests/${encodeURIComponent(testId)}/ledger`);

  if (loading) return <Loading rows={3} />;
  if (error || !data) return <LoadError message={error ?? "We couldn't load the daily log."} onRetry={reload} />;

  const rows = data.rows;
  // Reserve and income only change when an order fills, so the smallest saved reserve is the lowest there was.
  const lowRow = rows.length ? rows.reduce((a, r) => (r.reserve < a.reserve ? r : a)) : null;
  const lowText = data.lowest_reserve ?? (lowRow ? { value: lowRow.reserve, date: lowRow.date } : null);
  const income = data.income_taken ?? rows.at(-1)?.income_total ?? 0;

  return (
    <div className="grid gap-12">
      <NextOrders orders={data.next_orders} />

      <section aria-labelledby="reserve" className="grid max-w-2xl gap-3">
        <h2 id="reserve" className={H2}>
          Cash reserve and income
        </h2>
        <dl className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-2 tabular-nums">
          <dt className="text-ink-secondary">Income taken out</dt>
          <dd className="text-end font-semibold">{usd2(income)}</dd>
          <dt className="text-ink-secondary">Lowest cash reserve</dt>
          <dd className="text-end font-semibold">{lowText ? usd2(lowText.value) : "–"}</dd>
          {lowText ? (
            <>
              <dt className="text-ink-secondary">Reached on</dt>
              <dd className="text-end">{day(lowText.date)}</dd>
            </>
          ) : null}
        </dl>
        <p className="text-ink-secondary">
          The return above counts income taken as money you still own. The cash reserve can run close to zero. When it is low, the method buys
          less, and a fall in price can leave it with little left to buy with.
        </p>
      </section>

      <section aria-labelledby="log" className="grid gap-3">
        <h2 id="log" className={H2}>
          Daily log
        </h2>
        {rows.length === 0 ? (
          <p className="text-ink-secondary">No order was filled during this test.</p>
        ) : (
          <>
            <p className="text-ink-secondary">
              Each row is a day with a filled order. The balance price is the base amount divided by the shares held.
            </p>
            <Table rows={rows} />
          </>
        )}
      </section>
    </div>
  );
}
