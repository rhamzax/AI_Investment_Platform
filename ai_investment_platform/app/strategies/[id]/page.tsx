import Link from "next/link";
import { notFound } from "next/navigation";

import { PRIMARY_BTN } from "@/components/AuthCard";
import { ChangeNumber } from "@/components/ChangeNumber";
import { Rules } from "@/components/Rules";
import { RunTestButton } from "@/components/RunTestButton";
import { Disclaimer, SampleLabel } from "@/components/SampleLabel";
import { day, signedPct } from "@/lib/format";
import type { BacktestRow } from "@/lib/m1Types";
import { fetchStrategyDetail, SAMPLES_ON } from "@/lib/queries";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

function status(t: BacktestRow | null) {
  if (!t) return "Not tested yet";
  return t.status === "done" ? "Tested" : t.status === "running" ? "Test running" : "Test failed";
}

export default async function StrategyPage({ params }: { params: Promise<{ id: string }> }) {
  if (!SAMPLES_ON) notFound(); // until the backend is ready
  const { id } = await params;
  const detail = await fetchStrategyDetail(await createClient(), id);
  if (!detail) notFound();
  const { strategy, versions } = detail;
  const latest = versions[0];
  const test = latest.backtest;

  return (
    <div className="mx-auto grid w-full max-w-[1160px] gap-12 px-5 py-6 min-[900px]:px-10">
      <div className="grid justify-items-start gap-3">
        <Link href="/strategies" className="inline-flex min-h-11 items-center underline underline-offset-4">
          Back to your strategies
        </Link>
        {SAMPLES_ON ? <SampleLabel /> : null}
        <h1 className="text-4xl font-semibold leading-tight tracking-tight min-[900px]:text-6xl">{strategy.name}</h1>
        <p className="flex flex-wrap gap-2">
          <span className="rounded-full bg-neutral-surface px-3 py-1 font-semibold">Version {latest.version.version}, latest</span>
          {test?.status === "done" ? (
            <span className="rounded-full bg-neutral-surface px-3 py-1 font-semibold">Tested</span>
          ) : (
            <span className="px-1 py-1 text-ink-secondary">{status(test)}</span>
          )}
        </p>
        <div className="mt-2 w-full">
          {test?.status === "done" || test?.status === "running" ? (
            <Link
              href={`/strategies/${strategy.id}/v/${latest.version.version}`}
              className={`${PRIMARY_BTN} sm:max-w-xs`}
            >
              {test.status === "done" ? "See the results" : "See the running test"}
            </Link>
          ) : (
            <RunTestButton
              versionId={latest.version.id}
              strategyId={strategy.id}
              version={latest.version.version}
              sample={SAMPLES_ON}
              label={test ? "Run the test again" : "Run the test"}
            />
          )}
        </div>
      </div>

      <section aria-labelledby="rules" className="grid gap-4">
        <h2 id="rules" className="text-2xl font-semibold tracking-tight min-[900px]:text-4xl">
          The rules
        </h2>
        <Rules text={latest.version.rules_text} />
      </section>

      <section aria-labelledby="change" className="grid max-w-xl gap-4">
        <h2 id="change" className="text-2xl font-semibold tracking-tight">
          Change one number
        </h2>
        <ChangeNumber
          key={latest.version.version}
          strategyId={strategy.id}
          baseVersion={latest.version.version}
          spec={latest.version.spec}
          sample={SAMPLES_ON}
        />
      </section>

      <section aria-labelledby="versions" className="grid gap-3">
        <h2 id="versions" className="text-2xl font-semibold tracking-tight">
          Versions
        </h2>
        <ul className="divide-y divide-line">
          {versions.map(({ version, backtest }) => (
            <li key={version.id}>
              <Link
                href={`/strategies/${strategy.id}/v/${version.version}`}
                className="grid min-h-14 grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 py-3"
              >
                <span className="font-semibold">Version {version.version}</span>
                <span className="text-end font-semibold tabular-nums">
                  {backtest?.status === "done" && backtest.in_sample ? signedPct(backtest.in_sample.total_return) : ""}
                </span>
                <span className="text-sm text-ink-secondary">{day(version.created_at)}</span>
                <span className="text-end text-sm text-ink-secondary">{status(backtest)}</span>
              </Link>
            </li>
          ))}
        </ul>
        {versions.length > 1 ? (
          <p className="text-ink-secondary">
            You have tried {versions.length} versions. The more versions you try, the more likely a good result is luck.
          </p>
        ) : null}
        <p className="text-sm text-ink-secondary">The return shown is for the dates the rules were built on.</p>
        <Disclaimer />
      </section>
    </div>
  );
}
