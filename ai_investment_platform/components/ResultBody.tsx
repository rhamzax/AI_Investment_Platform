"use client";

import { TriangleAlert } from "lucide-react";
import { useState } from "react";

import { BacktestChart } from "@/components/BacktestChart";
import { Inspect } from "@/components/Inspect";
import { Ledger } from "@/components/Ledger";
import { NoTradesNote } from "@/components/NoTradesNote";
import { Rules } from "@/components/Rules";
import { neverBought, shownWarnings } from "@/lib/strategyRows";
import { SpyPair } from "@/components/SpyPair";
import { TradeList } from "@/components/TradeList";
import { day, orNone, plainPct, signedPct, signedPoints, tone, usd0 } from "@/lib/format";
import type { BacktestRow, ComparisonRow, PeriodMetrics } from "@/lib/m1Types";

const H2 = "text-base font-semibold";

// One period's headline: big return, then SPY on the same dates. The points against SPY come from the row.
function Headline({ label, dates, m, hold }: { label: string; dates: string; m: PeriodMetrics; hold?: string }) {
  return (
    <div className="grid gap-2">
      <p className="text-sm text-ink-secondary">
        {label} · {dates}
      </p>
      <SpyPair strategy={m.total_return} spy={m.spy_return} points={m.vs_spy_points} hold={hold ? { name: hold, value: m.hold_return } : undefined} />
    </div>
  );
}

const NA = <span className="text-ink-secondary">–</span>;

function Numbers({ seen, held, hold }: { seen: PeriodMetrics | null; held: PeriodMetrics | null; hold?: string }) {
  const rows: [string, (m: PeriodMetrics) => React.ReactNode][] = [
    ["Return", (m) => <span className={`font-semibold ${tone(m.total_return)}`}>{signedPct(m.total_return)}</span>],
    ["SPY, same dates", (m) => signedPct(m.spy_return)],
    ...(hold ? [[`${hold}, bought and held`, (m: PeriodMetrics) => orNone(m.hold_return, signedPct)] as [string, (m: PeriodMetrics) => React.ReactNode]] : []),
    ["Against SPY", (m) => (m.vs_spy_points !== undefined ? signedPoints(m.vs_spy_points) : NA)],
    ["Biggest fall", (m) => signedPct(m.max_drawdown)],
    [hold ? "Orders filled" : "Trades closed", (m) => String(m.trades)],
    ["Win rate", (m) => orNone(m.win_rate, plainPct)],
    ["Sharpe ratio", (m) => orNone(m.sharpe, (n) => n.toFixed(2))],
  ];
  return (
    <table className="w-full border-collapse text-start">
      <caption className="sr-only">Key numbers for the dates the rules were built on and for the held-out dates</caption>
      <thead>
        <tr className="border-b border-line text-sm text-ink-secondary">
          <td />
          <th scope="col" className="py-2 text-end font-semibold">Built on</th>
          <th scope="col" className="py-2 text-end font-semibold">Held out</th>
        </tr>
      </thead>
      <tbody className="divide-y divide-line">
        {rows.map(([label, cell]) => (
          <tr key={label}>
            <th scope="row" className="min-h-11 py-3 pe-3 text-start font-normal text-ink-secondary">
              {label}
            </th>
            <td className="py-3 text-end tabular-nums">{seen ? cell(seen) : NA}</td>
            <td className="py-3 ps-3 text-end tabular-nums">{held ? cell(held) : NA}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

// Ending value and return over the whole test, one block per investment, all the same size. Read from the saved rows.
function Overview({ rows, dates, hold }: { rows: ComparisonRow[]; dates: string; hold?: string }) {
  return (
    <section aria-label="Whole test" className="grid gap-3">
      <p className="text-sm text-ink-secondary">Whole test · {dates}</p>
      <div className="grid grid-cols-3 gap-3 min-[600px]:gap-6">
        {rows.map((r) => (
          <div key={r.name} className="grid min-w-0 gap-1">
            <p className="text-sm text-ink-secondary">{r.name === "Strategy" ? "Your strategy" : r.name === hold ? `${r.name}, bought and held` : r.name}</p>
            <p className="text-lg font-semibold tracking-tight tabular-nums min-[600px]:text-2xl">{usd0(r.end)}</p>
            <p className={`font-semibold tabular-nums ${tone(r.return)}`}>{signedPct(r.return)}</p>
          </div>
        ))}
      </div>
      <p className="max-w-xl text-sm text-ink-secondary">
        These figures cover every date, including the built-on dates the rules were shaped on. Held-out figures are below.
      </p>
    </section>
  );
}

function Comparison({ rows }: { rows: ComparisonRow[] }) {
  const th = "py-2 pe-2 text-end font-semibold";
  const names = rows.map((r) => r.name);
  const list = `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`;
  return (
    <section aria-labelledby="compare" className="grid gap-3">
      <h2 id="compare" className={H2}>
        {list}
      </h2>
      <table className="w-full border-collapse text-start text-xs min-[600px]:text-sm">
        <caption className="sr-only">Ending value, return, yearly growth and biggest fall for {list}</caption>
        <thead>
          <tr className="border-b border-line text-ink-secondary">
            <th scope="col" className="py-2 pe-2 text-start font-semibold">Investment</th>
            <th scope="col" className={th}>Ending</th>
            <th scope="col" className={th}>Return</th>
            <th scope="col" className={th}>CAGR</th>
            <th scope="col" className={`${th} pe-0`}>Max DD</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line tabular-nums">
          {rows.map((r) => (
            <tr key={r.name}>
              <th scope="row" className="py-3 pe-2 text-start font-semibold">{r.name}</th>
              <td className="py-3 pe-2 text-end">{usd0(r.end)}</td>
              <td className={`py-3 pe-2 text-end font-semibold ${tone(r.return)}`}>{signedPct(r.return)}</td>
              <td className="py-3 pe-2 text-end">{orNone(r.cagr, signedPct)}</td>
              <td className="py-3 text-end">{signedPct(r.max_drawdown)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <dl className="grid gap-1 text-sm text-ink-secondary">
        <div>
          <dt className="inline font-semibold text-ink">CAGR: </dt>
          <dd className="inline">average growth per year. A dash means the test is under a year.</dd>
        </div>
        <div>
          <dt className="inline font-semibold text-ink">Max DD: </dt>
          <dd className="inline">the biggest fall from a high to a later low.</dd>
        </div>
      </dl>
    </section>
  );
}

export function ResultBody({
  test,
  versionCount,
  rulesText,
  strategyId,
  core = false,
}: {
  test: BacktestRow;
  versionCount: number;
  rulesText: string;
  strategyId: string;
  core?: boolean; // a Core Position test: the fund bought and held sits beside SPY, and the daily log replaces the trade list
}) {
  // The last built-on trading day and the first held-out day, as the details route sends them. Until it has
  // loaded (or when the test has no daily record) the saved split date stands in.
  const [route, setRoute] = useState<{ builtEnd: string; heldStart: string | null } | null>(null);
  const builtEnd = route?.builtEnd ?? test.split_date;
  const heldStart = route?.heldStart ?? test.split_date;
  const warnings = shownWarnings(test);
  const compare = test.spy?.comparison?.length ? test.spy.comparison : null;
  const hasQqq = !!test.curve?.some((p) => p.qqq != null);
  const hold = core ? (test.spy?.hold_ticker ?? compare?.[2]?.name) : undefined;
  return (
    <div className="grid gap-12">
      {neverBought(test) ? <NoTradesNote strategyId={strategyId} /> : null}
      {compare ? <Overview rows={compare} hold={hold} dates={`${day(test.start_date)} to ${day(test.end_date)}`} /> : null}
      {core ? (
        <div className="grid max-w-xl gap-2 text-ink-secondary">
          <p>
            This method can trail simply holding the fund{hold ? `, so ${hold} bought and held is shown beside it` : ""}. All three
            start with the same money.
          </p>
          <p>The return counts income taken out as money you still own.</p>
        </div>
      ) : null}

      {test.curve && test.split_date ? (
        <div className="grid gap-3">
          {core ? (
            <BacktestChart curve={test.curve} splitDate={test.split_date} trades={test.trades ?? []} holdName={hold} />
          ) : (
            <Inspect testId={test.id} curve={test.curve} splitDate={test.split_date} trades={test.trades ?? []} onDates={setRoute} />
          )}
          {!core && (!compare || !hasQqq) ? (
            <p className="text-sm text-ink-secondary">Run this test again to compare it with QQQ.</p>
          ) : null}
        </div>
      ) : null}

      {compare ? <Comparison rows={compare} /> : null}

      <section aria-label="Returns" className="grid gap-3">
        <div className="grid gap-6 min-[600px]:grid-cols-2">
          {test.in_sample ? (
            <Headline label="Built on" dates={`${day(test.start_date)} to ${day(builtEnd)}`} m={test.in_sample} hold={hold} />
          ) : (
            <p className="text-ink-secondary">No numbers were saved for the built-on dates.</p>
          )}
          {test.held_out ? (
            <Headline label="Held out" dates={`${day(heldStart)} to ${day(test.end_date)}`} m={test.held_out} hold={hold} />
          ) : (
            <p className="text-ink-secondary">No numbers were saved for the held-out dates.</p>
          )}
        </div>
        <p className="max-w-xl text-ink-secondary">
          The held-out dates were kept out of sight while the rules were built. This is the fairer look. The whole-test
          figures above include the built-on dates, which the rules were shaped on.
        </p>
      </section>

      <section aria-labelledby="numbers" className="grid max-w-2xl gap-3">
        <h2 id="numbers" className={H2}>
          The numbers
        </h2>
        <Numbers seen={test.in_sample} held={test.held_out} hold={hold} />
        <p className="text-sm text-ink-secondary">
          &ldquo;Built on&rdquo; is {day(test.start_date)} to {day(builtEnd)}. The rules were shaped while looking
          at these dates, so they flatter the result.
        </p>
        {core ? (
          <p className="text-sm text-ink-secondary">
            Win rate is a dash because this method has no round trips: it keeps buying and selling a small part of what it holds.
          </p>
        ) : null}
      </section>

      <section aria-labelledby="warn" className="grid gap-3 rounded-2xl bg-warning p-5 text-warning-ink">
        <h2 id="warn" className="flex items-center gap-2 text-base font-semibold">
          <TriangleAlert size={24} strokeWidth={2.5} aria-hidden="true" className="shrink-0" />
          Warnings
        </h2>
        {warnings.length > 0 ? (
          <ul className="grid list-disc gap-2 ps-5">
            {warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        ) : (
          <p>The test returned no warnings.</p>
        )}
        {versionCount > 1 ? (
          <p>
            You have tried {versionCount} versions. The more versions you try, the more likely a good result is luck.
          </p>
        ) : null}
      </section>

      {core ? (
        <Ledger testId={test.id} />
      ) : (
        <section aria-labelledby="trades" className="grid gap-3">
          <h2 id="trades" className={H2}>
            Trades
          </h2>
          <TradeList trades={test.trades ?? []} warnings={test.warnings} />
        </section>
      )}

      <section aria-labelledby="rules" className="grid gap-4">
        <h2 id="rules" className={H2}>
          Rules
        </h2>
        <Rules text={rulesText} />
        {core ? <p className="text-ink-secondary">Lean does not check this method, so it is never marked Verified.</p> : null}
      </section>
    </div>
  );
}
