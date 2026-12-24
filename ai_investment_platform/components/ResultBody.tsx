import { ArrowLeftRight, Gauge, Target, TrendingDown, TrendingUp, TriangleAlert } from "lucide-react";

import { BacktestChart } from "@/components/BacktestChart";
import { StatTile } from "@/components/StatTile";
import { TradeList } from "@/components/TradeList";
import { day, plainPct, signedPct, tone } from "@/lib/format";
import type { BacktestRow, PeriodMetrics } from "@/lib/m1Types";

function Period({ id, title, blurb, m }: { id: string; title: string; blurb: string; m: PeriodMetrics | null }) {
  return (
    <section aria-labelledby={id} className="grid gap-4">
      <h2 id={id} className="text-2xl font-semibold tracking-tight min-[900px]:text-4xl">
        {title}
      </h2>
      <p className="max-w-prose text-ink-secondary">{blurb}</p>
      {m ? (
        <>
          <p>
            <span className="text-sm text-ink-secondary">Return of the strategy</span>
            <span className={`flex items-center gap-3 text-5xl font-semibold tabular-nums ${tone(m.total_return)}`}>
              {m.total_return < 0 ? (
                <TrendingDown size={40} strokeWidth={2.5} aria-hidden="true" className="shrink-0" />
              ) : (
                <TrendingUp size={40} strokeWidth={2.5} aria-hidden="true" className="shrink-0" />
              )}
              {signedPct(m.total_return)}
            </span>
            <span className="font-medium">SPY on the same dates: {signedPct(m.spy_return)}</span>
          </p>
          <div className="grid grid-cols-2 gap-3 min-[1100px]:grid-cols-4">
            <StatTile icon={TrendingDown} label="Biggest fall (max drawdown)" value={signedPct(m.max_drawdown)} />
            <StatTile icon={ArrowLeftRight} label="Trades" value={String(m.trades)} />
            <StatTile icon={Target} label="Win rate" value={plainPct(m.win_rate)} />
            <StatTile icon={Gauge} label="Sharpe ratio" value={m.sharpe.toFixed(2)} />
          </div>
        </>
      ) : (
        <p className="text-ink-secondary">No numbers were saved for these dates.</p>
      )}
    </section>
  );
}

export function ResultBody({ test, versionCount }: { test: BacktestRow; versionCount: number }) {
  return (
    <div className="grid gap-12">
      <p className="text-ink-secondary">
        Tested on prices from {day(test.start_date)} to {day(test.end_date)}. Held-out dates start on{" "}
        {day(test.split_date)}.
      </p>

      <Period
        id="seen"
        title="On the dates it was built on"
        blurb="The rules were shaped while looking at these dates, so they flatter the result."
        m={test.in_sample}
      />

      {test.curve ? <BacktestChart curve={test.curve} splitDate={test.split_date} /> : null}

      <Period
        id="held"
        title="On the held-out dates"
        blurb="The last part of the dates, kept out of sight while the rules were built. This is the fairer look."
        m={test.held_out}
      />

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
        <h2 id="trades" className="text-2xl font-semibold tracking-tight">
          Trades
        </h2>
        <TradeList trades={test.trades ?? []} />
      </section>
    </div>
  );
}
