"use client";

import Link from "next/link";
import { useId, useState } from "react";

import { Return, Spark, StatusChip } from "@/components/StrategyBits";
import { day, signedPoints, tone } from "@/lib/format";
import { FIELD } from "@/components/IdeaForm";
import { STATUS_LABEL, type ListRow } from "@/lib/strategyRows";

const SORTS = {
  changed: { label: "Recently changed", cmp: (a: ListRow, b: ListRow) => b.changed.localeCompare(a.changed) },
  name: { label: "Name", cmp: (a: ListRow, b: ListRow) => a.name.localeCompare(b.name) },
  state: { label: "State", cmp: (a: ListRow, b: ListRow) => STATUS_LABEL[a.status].localeCompare(STATUS_LABEL[b.status]) },
  // Strategies with no return yet go last.
  ret: { label: "Backtest return", cmp: (a: ListRow, b: ListRow) => (b.ret ?? -Infinity) - (a.ret ?? -Infinity) },
} as const;
type SortKey = keyof typeof SORTS;

export const SAVED_LIMIT = 25;

const DASH = <span className="text-ink-secondary">–</span>;
const NO_TRADES = <span className="font-semibold">No trades</span>;
const spyCell = (v: number | null) => (v !== null ? <Return value={v} /> : DASH);

// Phone: stacked rows. Desktop (900 px and up): a table. Both are in the page; CSS shows one.
export function StrategyList({ rows }: { rows: ListRow[] }) {
  const [sort, setSort] = useState<SortKey>("changed");
  const id = useId();
  const sorted = [...rows].sort(SORTS[sort].cmp);

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
        <p className="text-ink-secondary">
          {rows.length} of {SAVED_LIMIT} saved
        </p>
        <div className="grid w-full gap-1.5 min-[900px]:w-64">
          <label htmlFor={id} className="text-sm font-semibold">
            Sort by
          </label>
          <select id={id} value={sort} onChange={(e) => setSort(e.target.value as SortKey)} className={`${FIELD} min-h-11`}>
            {Object.entries(SORTS).map(([k, s]) => (
              <option key={k} value={k}>
                {s.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <ul className="divide-y divide-line overflow-hidden rounded-2xl border border-line bg-card min-[900px]:hidden">
        {sorted.map((r) => (
          <li key={r.id}>
            <Link href={`/strategies/${r.id}`} className="grid min-h-16 gap-2 px-5 py-3 hover:bg-card-hover">
              <span className="break-words font-semibold">{r.name}</span>
              <span className="flex items-center justify-between gap-3">
                <StatusChip status={r.status} />
                {r.spark ? <Spark data={r.spark} /> : null}
              </span>
              {r.ret !== null ? (
                <span className="grid grid-cols-2 gap-3 text-sm">
                  <span className="grid gap-0.5">
                    <span className="text-ink-secondary">Strategy, backtest</span>
                    {r.noTrades ? NO_TRADES : <Return value={r.ret} />}
                  </span>
                  <span className="grid gap-0.5">
                    <span className="text-ink-secondary">SPY, same dates</span>
                    {r.spy !== null ? <Return value={r.spy} /> : DASH}
                  </span>
                </span>
              ) : (
                <Return value={null} />
              )}
            </Link>
          </li>
        ))}
      </ul>

      <div className="@container hidden overflow-x-auto rounded-2xl border border-line bg-card min-[900px]:block">
        <table className="w-full border-collapse text-start">
          <caption className="sr-only">Your strategies</caption>
          <thead>
            <tr className="border-b border-line text-xs text-ink-secondary [&>th:first-child]:ps-5 [&>th:last-child]:pe-5">
              <th scope="col" className="py-3 pe-4 text-start font-medium">Strategy</th>
              <th scope="col" className="py-3 pe-4 text-start font-medium">State</th>
              <th scope="col" className="py-3 pe-4 text-start font-medium">Chart</th>
              <th scope="col" className="py-3 pe-3 text-end font-medium">Backtest return</th>
              <th scope="col" className="py-3 pe-3 text-end font-medium">SPY</th>
              <th scope="col" className="py-3 pe-3 text-end font-medium">Held-out dates</th>
              <th scope="col" className="py-3 pe-3 text-end font-medium">SPY</th>
              <th scope="col" className="hidden py-3 pe-3 text-end font-medium @4xl:table-cell">
                Against SPY<span className="block font-normal">backtest dates</span>
              </th>
              <th scope="col" className="hidden py-3 pe-4 text-end font-medium @4xl:table-cell">Versions</th>
              <th scope="col" className="hidden py-3 text-end font-medium @4xl:table-cell">Changed</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {sorted.map((r) => (
              <tr key={r.id} className="hover:bg-card-hover [&>td:last-child]:pe-5 [&>th]:ps-5">
                <th scope="row" className="min-h-11 py-3 pe-4 text-start font-semibold">
                  <Link href={`/strategies/${r.id}`} className="inline-flex min-h-11 items-center underline-offset-4 hover:underline">
                    {r.name}
                  </Link>
                </th>
                <td className="pe-4"><StatusChip status={r.status} /></td>
                <td className="pe-4">{r.spark ? <Spark data={r.spark} /> : null}</td>
                <td className="pe-3 text-end">{r.noTrades ? NO_TRADES : <Return value={r.ret} />}</td>
                <td className="pe-3 text-end">{r.ret !== null ? spyCell(r.spy) : DASH}</td>
                <td className="pe-3 text-end">{r.held !== null && !r.noTrades ? <Return value={r.held} /> : DASH}</td>
                <td className="pe-3 text-end">{r.held !== null ? spyCell(r.heldSpy) : DASH}</td>
                <td className={`hidden whitespace-nowrap pe-3 text-end tabular-nums @4xl:table-cell ${r.vsSpy !== null ? tone(r.vsSpy / 100) : ""}`}>
                  {r.vsSpy !== null ? signedPoints(r.vsSpy) : DASH}
                </td>
                <td className="hidden pe-4 text-end tabular-nums @4xl:table-cell">{r.versions}</td>
                <td className="hidden whitespace-nowrap text-end text-sm text-ink-secondary @4xl:table-cell">{day(r.changed)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
