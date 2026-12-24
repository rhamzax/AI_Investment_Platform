import { TriangleAlert } from "lucide-react";

import { BacktestChart } from "@/components/BacktestChart";
import { Rules } from "@/components/Rules";
import { TradeList } from "@/components/TradeList";
import { day, orNone, plainPct, signedPct, signedPoints, tone } from "@/lib/format";
import type { BacktestRow, PeriodMetrics } from "@/lib/m1Types";

const H2 = "text-2xl font-semibold tracking-tight";

// One period's headline: big return, then SPY on the same dates. The points against SPY come from the row.
function Headline({ label, dates, m }: { label: string; dates: string; m: PeriodMetrics }) {
  return (
    <div className="grid gap-2">
      <p className="text-sm text-ink-secondary">
        {label} · {dates}
      </p>
      <p className={`text-5xl font-bold leading-tight tracking-tight tabular-nums min-[900px]:text-6xl ${tone(m.total_return)}`}>
        {signedPct(m.total_return)}
      </p>
      <p className="text-ink-secondary">
        SPY on the same dates: <span className="font-semibold tabular-nums">{signedPct(m.spy_return)}</span>
        {m.vs_spy_points !== undefined ? (
          <>
            {" "}
            · <span className="tabular-nums">{signedPoints(m.vs_spy_points)}</span> against SPY
          </>
        ) : null}
      </p>
    </div>
  );
}

const NA = <span className="text-ink-secondary">–</span>;

function Numbers({ seen, held }: { seen: PeriodMetrics | null; held: PeriodMetrics | null }) {
  const rows: [string, (m: PeriodMetrics) => React.ReactNode][] = [
    ["Return", (m) => <span className={`font-semibold ${tone(m.total_return)}`}>{signedPct(m.total_return)}</span>],
    ["SPY, same dates", (m) => signedPct(m.spy_return)],
    ["Against SPY", (m) => (m.vs_spy_points !== undefined ? signedPoints(m.vs_spy_points) : NA)],
    ["Biggest fall", (m) => signedPct(m.max_drawdown)],
    ["Trades", (m) => String(m.trades)],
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

export function ResultBody({ test, versionCount, rulesText }: { test: BacktestRow; versionCount: number; rulesText: string }) {
  return (
    <div className="grid gap-12">
      <div className="grid items-start gap-8 min-[900px]:grid-cols-[minmax(0,1fr)_minmax(0,24rem)] min-[900px]:gap-12">
        <div className="grid gap-6">
          {test.in_sample ? (
            <Headline
              label="Backtest return, on the dates the rules were built on"
              dates={`${day(test.start_date)} to ${day(test.split_date)}`}
              m={test.in_sample}
            />
          ) : (
            <p className="text-ink-secondary">No numbers were saved for these dates.</p>
          )}
          {test.curve && test.split_date ? <BacktestChart curve={test.curve} splitDate={test.split_date} /> : null}
        </div>
        <section aria-labelledby="numbers" className="grid gap-3">
          <h2 id="numbers" className={H2}>
            The numbers
          </h2>
          <Numbers seen={test.in_sample} held={test.held_out} />
          <p className="text-sm text-ink-secondary">
            &ldquo;Built on&rdquo; is {day(test.start_date)} to {day(test.split_date)}. The rules were shaped while looking
            at these dates, so they flatter the result.
          </p>
        </section>
      </div>

      <section aria-labelledby="held" className="grid max-w-xl gap-3">
        <h2 id="held" className={H2}>
          Held-out period
        </h2>
        <p className="text-ink-secondary">
          The last part of the dates, kept out of sight while the rules were built. This is the fairer look.
        </p>
        {test.held_out ? (
          <Headline label="Return" dates={`${day(test.split_date)} to ${day(test.end_date)}`} m={test.held_out} />
        ) : (
          <p className="text-ink-secondary">No numbers were saved for these dates.</p>
        )}
      </section>

      <section aria-labelledby="warn" className="grid gap-3 rounded-2xl bg-warning p-5 text-warning-ink">
        <h2 id="warn" className="flex items-center gap-2 text-2xl font-semibold">
          <TriangleAlert size={24} strokeWidth={2.5} aria-hidden="true" className="shrink-0" />
          Warnings
        </h2>
        {test.warnings && test.warnings.length > 0 ? (
          <ul className="grid list-disc gap-2 ps-5">
            {test.warnings.map((w, i) => (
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

      <section aria-labelledby="trades" className="grid gap-3">
        <h2 id="trades" className={H2}>
          Trades
        </h2>
        <TradeList trades={test.trades ?? []} />
      </section>

      <section aria-labelledby="rules" className="grid gap-4">
        <h2 id="rules" className={H2}>
          Rules
        </h2>
        <Rules text={rulesText} />
      </section>
    </div>
  );
}
