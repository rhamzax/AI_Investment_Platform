import Link from "next/link";
import { notFound } from "next/navigation";

import { Poller, SlowNotice } from "@/components/Poller";
import { ResultBody } from "@/components/ResultBody";
import { RunTestButton } from "@/components/RunTestButton";
import { Disclaimer, SampleLabel } from "@/components/SampleLabel";
import { fetchResult, SAMPLES_ON } from "@/lib/queries";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

export default async function ResultPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string; n: string }>;
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  if (!SAMPLES_ON) notFound(); // until the backend is ready
  const { id, n } = await params;
  const { test: testId } = await searchParams;
  const version = Number(n);
  if (!Number.isInteger(version) || version < 1) notFound();

  const data = await fetchResult(await createClient(), id, version, typeof testId === "string" ? testId : undefined);
  if (!data) notFound();
  const { strategy, version: v, backtest: test } = data;

  return (
    <div className="mx-auto grid w-full max-w-[1160px] gap-8 px-5 py-6 min-[900px]:px-10">
      <div className="grid justify-items-start gap-3">
        <Link href={`/strategies/${strategy.id}`} className="inline-flex min-h-11 items-center underline underline-offset-4">
          Back to {strategy.name}
        </Link>
        {SAMPLES_ON ? <SampleLabel /> : null}
        <h1 className="text-4xl font-semibold leading-tight tracking-tight min-[900px]:text-6xl">{strategy.name}</h1>
        <p className="flex flex-wrap gap-2">
          <span className="rounded-full bg-neutral-surface px-3 py-1 font-semibold">Version {v.version}</span>
          {test?.status === "done" ? (
            <span className="rounded-full bg-neutral-surface px-3 py-1 font-semibold">Tested</span>
          ) : null}
        </p>
      </div>

      {!test ? (
        <section className="grid gap-4">
          <h2 className="text-2xl font-semibold">Not tested yet</h2>
          <p className="text-ink-secondary">Run the test to see how these rules did on past prices.</p>
          <RunTestButton versionId={v.id} strategyId={strategy.id} version={v.version} sample={SAMPLES_ON} label="Run the test" />
        </section>
      ) : test.status === "running" ? (
        <section className="grid gap-4" aria-labelledby="running">
          <Poller active />
          <h2 id="running" className="text-2xl font-semibold">
            Running the test
          </h2>
          <p role="status">Checking the rules on past prices. This usually takes under 10 seconds.</p>
          <SlowNotice since={test.created_at} />
        </section>
      ) : test.status === "failed" ? (
        <section className="grid gap-4">
          <h2 className="text-2xl font-semibold">The test failed</h2>
          <p className="rounded-2xl bg-card p-5">{test.error ?? "Test failed, try again"}</p>
          <RunTestButton versionId={v.id} strategyId={strategy.id} version={v.version} sample={SAMPLES_ON} label="Run the test again" />
        </section>
      ) : (
        <ResultBody test={test} versionCount={data.versionCount} />
      )}

      <Disclaimer />
    </div>
  );
}
