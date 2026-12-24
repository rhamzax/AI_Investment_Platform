import Link from "next/link";

import { BacktestChart } from "@/components/BacktestChart";
import { IdeaForm } from "@/components/IdeaForm";
import { NextSteps } from "@/components/NextSteps";
import { NotSetUp } from "@/components/NotSetUp";
import { StrategiesSection } from "@/components/StrategiesSection";
import { Return } from "@/components/StrategyBits";
import { signedPoints, tone } from "@/lib/format";
import { fetchStrategies, read } from "@/lib/queries";
import { toListRow } from "@/lib/strategyRows";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

// Home: what the app does and the idea box. With no strategies, three steps sit beside the box.
// Otherwise the newest result sits beside it, then the strategies list.
export default async function HomePage() {
  const loaded = await read(async () => fetchStrategies(await createClient()));
  const strategies = loaded.ready ? loaded.data : [];
  const rows = strategies.map(toListRow);
  const newest = strategies
    .filter((s) => s.latest.backtest?.status === "done" && s.latest.backtest.curve)
    .sort((a, b) => b.changed.localeCompare(a.changed))[0];
  const test = newest?.latest.backtest;
  const row = newest && toListRow(newest);

  return (
    <div className="mx-auto grid w-full max-w-[2200px] gap-12 px-5 py-6 min-[900px]:px-10">
      <div className="grid gap-10 min-[1200px]:grid-cols-2 min-[1200px]:gap-16">
        <div className="grid content-start gap-6">
          <div className="grid justify-items-start gap-3">
            <h1 className="text-4xl font-semibold leading-tight tracking-tight min-[900px]:text-5xl">
              Test a trading idea on past prices
            </h1>
            <p className="max-w-2xl text-lg text-ink-secondary">
              Write it in plain English. Agentum turns it into exact rules, runs them on past prices, and shows how they
              did against SPY, a fund that tracks the S&amp;P 500.
            </p>
          </div>
          <IdeaForm />
        </div>

        {!loaded.ready ? (
          <NotSetUp />
        ) : newest && test?.curve && row ? (
          <section aria-labelledby="newest" className="grid content-start gap-5">
            <div className="flex flex-wrap items-baseline justify-between gap-x-6">
              <h2 id="newest" className="text-2xl font-semibold tracking-tight">
                Latest result: {newest.strategy.name}
              </h2>
              <Link
                href={`/strategies/${newest.strategy.id}/v/${newest.latest.version}`}
                className="inline-flex min-h-11 items-center font-semibold underline underline-offset-4"
              >
                See the full result
              </Link>
            </div>
            <dl className="flex flex-wrap gap-x-12 gap-y-4 text-2xl">
              <div>
                <dt className="text-sm text-ink-secondary">Backtest return</dt>
                <dd><Return value={row.ret} /></dd>
              </div>
              {row.held !== null ? (
                <div>
                  <dt className="text-sm text-ink-secondary">Held-out dates</dt>
                  <dd><Return value={row.held} /></dd>
                </div>
              ) : null}
              {row.vsSpy !== null ? (
                <div>
                  <dt className="text-sm text-ink-secondary">Against SPY</dt>
                  <dd className={`tabular-nums ${tone(row.vsSpy / 100)}`}>{signedPoints(row.vsSpy)}</dd>
                </div>
              ) : null}
            </dl>
            {test.split_date ? <BacktestChart curve={test.curve} splitDate={test.split_date} /> : null}
          </section>
        ) : rows.length === 0 ? (
          <NextSteps />
        ) : null}
      </div>
      {loaded.ready ? <StrategiesSection rows={rows} headingId="home-list" /> : null}
    </div>
  );
}
