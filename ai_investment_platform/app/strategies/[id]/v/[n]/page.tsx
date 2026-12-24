import Link from "next/link";
import { notFound } from "next/navigation";

import { WorkingOnIt } from "@/components/BuildProgress";
import { Poller, SlowNotice } from "@/components/Poller";
import { RunningChart } from "@/components/RunningChart";
import { ResultBody } from "@/components/ResultBody";
import { RunTestButton } from "@/components/RunTestButton";
import { Disclaimer } from "@/components/Disclaimer";
import { ImproveSection } from "@/components/ImproveSection";
import { NotSetUp } from "@/components/NotSetUp";
import { Chip, StatusChip } from "@/components/StrategyBits";
import { isCore } from "@/lib/coreSpec";
import { fetchResult, read } from "@/lib/queries";
import { statusOf } from "@/lib/strategyRows";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

export default async function ResultPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string; n: string }>;
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  const { id, n } = await params;
  const { test: testId } = await searchParams;
  const version = Number(n);
  if (!Number.isInteger(version) || version < 1) notFound();

  const loaded = await read(async () =>
    fetchResult(await createClient(), id, version, typeof testId === "string" ? testId : undefined),
  );
  if (!loaded.ready) {
    return (
      <div className="mx-auto grid w-full max-w-5xl gap-6 px-5 py-6 text-sm min-[900px]:px-6 min-[900px]:py-12">
        <NotSetUp />
      </div>
    );
  }
  const data = loaded.data;
  if (!data) notFound();
  const { strategy, version: v, backtest: test } = data;

  return (
    <div className="mx-auto grid w-full max-w-5xl gap-8 px-5 py-6 text-sm min-[900px]:px-6 min-[900px]:py-12">
      <div className="grid justify-items-start gap-3">
        <Link href={`/strategies/${strategy.id}`} className="inline-flex min-h-11 items-center underline underline-offset-4">
          Back to {strategy.name}
        </Link>
        <h1 className="text-2xl font-semibold tracking-tight">{strategy.name}</h1>
        <p className="flex flex-wrap items-center gap-2">
          <Chip>Version {v.version}</Chip>
          <StatusChip status={statusOf(test)} />
        </p>
        <Disclaimer />
      </div>

      {!test ? (
        <section className="grid gap-4">
          <h2 className="text-base font-semibold">Not tested yet</h2>
          <p className="text-ink-secondary">Run the test to see how these rules did on past prices.</p>
          <RunTestButton versionId={v.id} strategyId={strategy.id} version={v.version} label="Run backtest" />
        </section>
      ) : test.status === "running" ? (
        <section className="grid gap-4" aria-labelledby="running">
          <Poller active />
          <h2 id="running" className="text-base font-semibold">
            Running the test
          </h2>
          <RunningChart />
          <WorkingOnIt>Checking the rules on past prices.</WorkingOnIt>
          <SlowNotice since={test.created_at} />
        </section>
      ) : test.status === "failed" ? (
        <section className="grid gap-4">
          <h2 className="text-base font-semibold">The test failed</h2>
          <p className="rounded-2xl border border-line bg-card p-5">{test.error ?? "Test failed, try again"}</p>
          <RunTestButton versionId={v.id} strategyId={strategy.id} version={v.version} label="Run the test again" />
        </section>
      ) : (
        <div className="fade-in grid gap-12">
          <ResultBody test={test} versionCount={data.versionCount} rulesText={v.rules_text} strategyId={strategy.id} core={isCore(v.spec)} />
          {/* Core Position has no rules to change, so only rules versions can be improved. */}
          {isCore(v.spec) ? null : <ImproveSection strategyId={strategy.id} version={v.version} />}
        </div>
      )}
    </div>
  );
}
