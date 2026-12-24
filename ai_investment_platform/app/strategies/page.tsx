import Link from "next/link";
import { notFound } from "next/navigation";

import { PRIMARY_BTN } from "@/components/AuthCard";
import { Disclaimer, SampleLabel } from "@/components/SampleLabel";
import { signedPct } from "@/lib/format";
import type { BacktestRow } from "@/lib/m1Types";
import { fetchStrategies, SAMPLES_ON } from "@/lib/queries";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

const statusText = (t: BacktestRow | null) =>
  !t ? "Not tested yet" : t.status === "running" ? "Test running" : t.status === "failed" ? "Test failed" : "Tested";

export default async function StrategiesPage({
  searchParams,
}: {
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  if (!SAMPLES_ON) notFound(); // until the backend is ready
  const { sample } = await searchParams;
  // ?sample=empty shows the empty state while only sample rows exist.
  const rows = sample === "empty" ? [] : await fetchStrategies(await createClient());

  return (
    <div className="mx-auto grid w-full max-w-[1160px] gap-6 px-5 py-6 min-[900px]:px-10">
      <div className="grid justify-items-start gap-3">
        {SAMPLES_ON ? <SampleLabel /> : null}
        <h1 className="text-4xl font-semibold leading-tight tracking-tight min-[900px]:text-6xl">Your strategies</h1>
      </div>

      {rows.length === 0 ? (
        <section className="grid max-w-md gap-4" aria-labelledby="empty">
          <h2 id="empty" className="text-2xl font-semibold">
            No strategies yet
          </h2>
          <p className="text-ink-secondary">
            Describe a trading idea in plain English. We turn it into rules, then test them on past prices.
          </p>
          <Link href="/new" className={`${PRIMARY_BTN} sm:max-w-xs`}>
            Describe an idea
          </Link>
          <p className="text-sm text-ink-secondary">
            Or try: &ldquo;Buy SPY when it closes above its 200-day average&rdquo;
          </p>
        </section>
      ) : (
        <>
          <p className="text-ink-secondary">{rows.length} of 25 saved</p>
          <ul className="divide-y divide-line">
            {rows.map(({ strategy, versions, latest }) => {
              const t = latest.backtest;
              const done = t?.status === "done" ? t : null;
              return (
                <li key={strategy.id}>
                  <Link
                    href={`/strategies/${strategy.id}`}
                    className="grid min-h-16 grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1 py-4"
                  >
                    <span className="min-w-0 break-words text-xl font-semibold">{strategy.name}</span>
                    <span className="text-end text-xl font-semibold tabular-nums">
                      {done?.in_sample ? signedPct(done.in_sample.total_return) : ""}
                    </span>
                    <span className="flex flex-wrap items-center gap-2 text-sm text-ink-secondary">
                      Version {latest.version} of {versions}
                      {done ? (
                        <span className="rounded-full bg-neutral-surface px-2.5 py-0.5 font-semibold text-ink">Tested</span>
                      ) : (
                        <span>{statusText(t)}</span>
                      )}
                    </span>
                    <span className="text-end text-sm text-ink-secondary">
                      {done?.held_out ? `Held-out dates ${signedPct(done.held_out.total_return)}` : ""}
                    </span>
                  </Link>
                </li>
              );
            })}
          </ul>
          <p className="text-sm text-ink-secondary">
            The big number is the return on the dates the rules were built on. The held-out dates are the fairer look.
          </p>
          <Link href="/new" className={`${PRIMARY_BTN} sm:max-w-xs`}>
            Test a new idea
          </Link>
        </>
      )}
      <Disclaimer />
    </div>
  );
}
