import Link from "next/link";
import { notFound } from "next/navigation";

import { APP_PRIMARY, APP_SECONDARY } from "@/components/AuthCard";
import { Rules } from "@/components/Rules";
import { RunTestButton } from "@/components/RunTestButton";
import { BacktestChart } from "@/components/BacktestChart";
import { Disclaimer } from "@/components/Disclaimer";
import { NotSetUp } from "@/components/NotSetUp";
import { SpyPair } from "@/components/SpyPair";
import { Chip, Return, StatusChip } from "@/components/StrategyBits";
import { day } from "@/lib/format";
import { isCore } from "@/lib/coreSpec";
import { fetchStrategyDetail, read } from "@/lib/queries";
import { NoTradesNote } from "@/components/NoTradesNote";
import { changeList, neverBought, shownWarnings, statusOf, STATUS_LABEL } from "@/lib/strategyRows";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

const H2 = "text-base font-semibold";

export default async function StrategyPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const loaded = await read(async () => fetchStrategyDetail(await createClient(), id));
  if (!loaded.ready) {
    return (
      <div className="mx-auto grid w-full max-w-5xl gap-6 px-5 py-6 text-sm min-[900px]:px-6 min-[900px]:py-12">
        <NotSetUp />
      </div>
    );
  }
  const detail = loaded.data;
  if (!detail) notFound();
  const { strategy, versions } = detail;
  const latest = versions[0];
  const previous = versions[1];
  const test = latest.backtest;
  const done = test?.status === "done" ? test : null;
  const hold = isCore(latest.version.spec) ? done?.spy?.hold_ticker : undefined; // Core Position: the fund bought and held
  const diff = previous ? changeList(previous.version.rules_text, latest.version.rules_text) : null;
  const next = latest.version.version + 1;

  return (
    <div className="mx-auto grid w-full max-w-5xl gap-8 px-5 py-6 text-sm min-[900px]:px-6 min-[900px]:py-12">
      <div className="grid justify-items-start gap-3">
        <Link href="/strategies" className="inline-flex min-h-11 items-center underline underline-offset-4">
          Back to my strategies
        </Link>
        <h1 className="text-2xl font-semibold tracking-tight">{strategy.name}</h1>
        <p className="flex flex-wrap items-center gap-2">
          <Chip>Version {latest.version.version} · latest</Chip>
          <StatusChip status={statusOf(test)} />
        </p>
      </div>

      <div className="grid items-start gap-8 min-[900px]:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] min-[900px]:gap-12 min-[1500px]:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
        {/* Phone order: result, rules, edit, what changed, versions. Desktop: rules on the left, result and versions on the right. */}
        <div className="grid gap-8 min-[900px]:contents">
          <section aria-labelledby="result" className="grid gap-3 min-[900px]:col-start-2 min-[900px]:row-start-1">
            <h2 id="result" className={H2}>
              {done ? "Backtest return" : "Not tested yet"}
            </h2>
            {done?.in_sample ? (
              <>
                {neverBought(done) ? <NoTradesNote strategyId={strategy.id} /> : null}
                <p className="text-sm text-ink-secondary">
                  {day(done.start_date)} to {day(done.split_date)}, the dates the rules were built on
                </p>
                <SpyPair strategy={done.in_sample.total_return} spy={done.in_sample.spy_return} points={done.in_sample.vs_spy_points} hold={hold ? { name: hold, value: done.in_sample.hold_return } : undefined} />
                {done.held_out ? (
                  <>
                    <p className="text-sm text-ink-secondary">
                      {day(done.split_date)} to {day(done.end_date)}, the held-out dates
                    </p>
                    <SpyPair strategy={done.held_out.total_return} spy={done.held_out.spy_return} points={done.held_out.vs_spy_points} hold={hold ? { name: hold, value: done.held_out.hold_return } : undefined} />
                  </>
                ) : null}
                {done.curve && done.split_date ? <BacktestChart curve={done.curve} splitDate={done.split_date} trades={done.trades ?? []} holdName={hold} /> : null}
                {shownWarnings(done).length > 0 ? (
                  <ul className="grid list-disc gap-1 rounded-2xl bg-warning p-4 ps-9 text-warning-ink">
                    {shownWarnings(done).map((w, i) => (
                      <li key={i}>{w}</li>
                    ))}
                  </ul>
                ) : null}
                <Disclaimer />
                <Link
                  href={`/strategies/${strategy.id}/v/${latest.version.version}`}
                  className="inline-flex min-h-11 items-center font-semibold underline underline-offset-4"
                >
                  See full results
                </Link>
              </>
            ) : (
              <>
                <p className="text-ink-secondary">
                  {test?.status === "running"
                    ? "The test is running."
                    : previous
                      ? `Version ${previous.version.version} stays as it is. This version needs its own test.`
                      : "Run the test to see how these rules did on past prices."}
                </p>
                {test?.status === "running" ? (
                  <Link href={`/strategies/${strategy.id}/v/${latest.version.version}`} className={`${APP_PRIMARY}`}>
                    See the running test
                  </Link>
                ) : (
                  <RunTestButton
                    versionId={latest.version.id}
                    strategyId={strategy.id}
                    version={latest.version.version}
                    label={test ? "Run backtest again" : "Run backtest"}
                  />
                )}
              </>
            )}
          </section>

          <section aria-labelledby="rules" className="grid content-start gap-4 min-[900px]:col-start-1 min-[900px]:row-start-1">
            <h2 id="rules" className={H2}>
              Rules
            </h2>
            <div className="rounded-2xl border border-line bg-card p-5">
              <Rules text={latest.version.rules_text} wide />
            </div>
            <Link href={`/strategies/${strategy.id}/edit`} className={`${APP_SECONDARY} justify-self-start`}>
              Edit rules
            </Link>
          </section>

          {diff ? (
            <section aria-labelledby="changed" className="grid content-start gap-3 min-[900px]:col-start-1 min-[900px]:row-start-2">
              <h2 id="changed" className={H2}>
                What changed from version {previous.version.version}
              </h2>
              {diff.length === 0 ? (
                <p className="text-ink-secondary">The rules read the same. Only the numbers behind them may differ.</p>
              ) : (
                <ul className="grid gap-3">
                  {diff.map(({ text, tag }) => (
                    <li key={tag + text} className="flex items-baseline gap-3">
                      <span className="w-20 shrink-0">
                        <Chip>{tag}</Chip>
                      </span>
                      <span>{text}</span>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          ) : null}

          <section aria-labelledby="versions" className="grid content-start gap-3 min-[900px]:col-start-2 min-[900px]:row-span-2 min-[900px]:row-start-2">
            <h2 id="versions" className={H2}>
              Versions
            </h2>
            <ul className="divide-y divide-line">
              {versions.map(({ version, backtest }) => {
                const here = version.version === latest.version.version;
                const ok = backtest?.status === "done" ? backtest : null;
                return (
                  <li key={version.id}>
                    <Link
                      href={`/strategies/${strategy.id}/v/${version.version}`}
                      className="grid min-h-11 grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 py-3"
                    >
                      <span className="font-semibold">Version {version.version}{here ? " · latest" : ""}</span>
                      <span className="text-end">{ok?.in_sample ? <Return value={ok.in_sample.total_return} /> : null}</span>
                      <span className="text-sm text-ink-secondary">
                        {day(version.created_at)} · {STATUS_LABEL[statusOf(backtest)]}
                      </span>
                      <span className="text-end">
                        {ok?.in_sample ? (
                          <>
                            SPY <Return value={ok.in_sample.spy_return} />
                          </>
                        ) : null}
                      </span>
                    </Link>
                  </li>
                );
              })}
            </ul>
            {previous ? (
              <Link
                href={`/compare?a=${strategy.id}:${previous.version.version}&b=${strategy.id}:${latest.version.version}`}
                className={`${APP_SECONDARY}`}
              >
                Compare version {previous.version.version} and {latest.version.version}
              </Link>
            ) : null}
            {versions.length > 1 ? (
              <p className="text-ink-secondary">
                You have tried {versions.length} versions. The more versions you try, the more likely a good result is luck.
              </p>
            ) : null}
            <p className="text-sm text-ink-secondary">
              Saving an edit makes version {next}. Saved versions never change.
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
