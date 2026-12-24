import Link from "next/link";
import { notFound } from "next/navigation";

import { Disclaimer, SampleLabel } from "@/components/SampleLabel";
import { fetchUsage } from "@/lib/queries";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

const H2 = "text-sm font-semibold uppercase tracking-wide text-ink-secondary";
const ROW = "flex items-center justify-between gap-4 py-3";

// The bar is drawn from the stored counts. The words beside it carry the same information.
function Meter({ label, used, limit }: { label: string; used: number; limit: number }) {
  return (
    <li className="grid gap-2 py-3">
      <div className="flex justify-between gap-4">
        <span>{label}</span>
        <span className="tabular-nums">
          {limit - used} of {limit} left
        </span>
      </div>
      <div aria-hidden="true" className="h-1.5 overflow-hidden rounded-full bg-neutral-surface">
        <div className="h-full rounded-full bg-ink" style={{ width: `${(used / limit) * 100}%` }} />
      </div>
    </li>
  );
}

export default async function UsagePage() {
  const usage = await fetchUsage(await createClient());
  if (!usage) notFound(); // until the backend is ready

  return (
    <div className="mx-auto grid w-full max-w-[1160px] gap-6 px-5 py-6 min-[900px]:px-10">
      <div className="grid justify-items-start gap-3">
        <Link href="/account" className="inline-flex min-h-11 items-center underline underline-offset-4">
          Back to account
        </Link>
        <SampleLabel />
        <h1 className="text-4xl font-semibold leading-tight tracking-tight min-[900px]:text-5xl">Usage</h1>
      </div>
      <div className="grid max-w-xl gap-6">
        <section aria-labelledby="today" className="rounded-2xl bg-card p-5">
          <h2 id="today" className={H2}>
            Today
          </h2>
          <ul className="divide-y divide-line">
            <Meter label="Ideas" {...usage.ideas} />
            <Meter label="Backtests" {...usage.backtests} />
          </ul>
          <p className="mt-2 text-sm text-ink-secondary">Resets at midnight UTC.</p>
        </section>
        <section aria-labelledby="always" className="rounded-2xl bg-card p-5">
          <h2 id="always" className={H2}>
            Always
          </h2>
          <ul className="divide-y divide-line">
            <li className={ROW}>
              <span>Saved strategies</span>
              <span className="tabular-nums">{usage.saved.used} of {usage.saved.limit}</span>
            </li>
            <li className={ROW}>
              <span>Paper trading at once</span>
              <span className="tabular-nums">{usage.paper.used} of {usage.paper.limit}</span>
            </li>
            <li className={ROW}>
              <span>Longest idea</span>
              <span className="tabular-nums">{usage.idea_chars.toLocaleString("en-US")} characters</span>
            </li>
          </ul>
        </section>
        <p className="text-ink-secondary">Backtests run one at a time. A second one waits until the first is done.</p>
        <Disclaimer />
      </div>
    </div>
  );
}
