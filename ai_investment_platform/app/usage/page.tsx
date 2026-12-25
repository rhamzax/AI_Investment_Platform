import Link from "next/link";

import { Disclaimer } from "@/components/Disclaimer";
import { NotSetUp } from "@/components/NotSetUp";
import { fetchUsage, read } from "@/lib/queries";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

const H2 = "text-sm font-semibold";
const ROW = "flex items-center justify-between gap-4 py-3";

// The bar is drawn from the stored counts. The words beside it carry the same information.
function Meter({ label, used, limit }: { label: string; used: number; limit: number | null }) {
  return (
    <li className="grid gap-2 py-3">
      <div className="flex justify-between gap-4">
        <span>{label}</span>
        <span className="tabular-nums">
          {limit == null ? `${used} used, no limit` : `${Math.max(0, limit - used)} of ${limit} left`}
        </span>
      </div>
      {limit == null ? null : (
        <div aria-hidden="true" className="h-1.5 overflow-hidden rounded-full bg-neutral-surface">
          <div className="h-full rounded-full bg-ink" style={{ width: `${Math.min(1, used / limit) * 100}%` }} />
        </div>
      )}
    </li>
  );
}

export default async function UsagePage() {
  const loaded = await read(async () => fetchUsage(await createClient()));
  const usage = loaded.ready ? loaded.data : null;

  return (
    <div className="mx-auto grid w-full max-w-5xl gap-6 px-5 py-6 text-sm min-[900px]:px-6 min-[900px]:py-12">
      <div className="grid justify-items-start gap-3">
        <Link href="/account" className="inline-flex min-h-11 items-center underline underline-offset-4">
          Back to account
        </Link>
        <h1 className="text-2xl font-semibold tracking-tight">Usage</h1>
      </div>
      <div className="grid max-w-xl gap-6">
        {!usage ? <NotSetUp /> : <>
        <section aria-labelledby="today" className="rounded-2xl border border-line bg-card p-5">
          <h2 id="today" className={H2}>
            Today
          </h2>
          <ul className="divide-y divide-line">
            <Meter label="Ideas" {...usage.ideas} />
            <Meter label="Backtests" {...usage.backtests} />
          </ul>
          <p className="mt-2 text-sm text-ink-secondary">Resets at midnight UTC.</p>
        </section>
        <section aria-labelledby="always" className="rounded-2xl border border-line bg-card p-5">
          <h2 id="always" className={H2}>
            Always
          </h2>
          <ul className="divide-y divide-line">
            <li className={ROW}>
              <span>Saved strategies</span>
              <span className="tabular-nums">{usage.saved.limit == null ? `${usage.saved.used}, no limit` : `${usage.saved.used} of ${usage.saved.limit}`}</span>
            </li>
            <li className={ROW}>
              <span>Longest idea</span>
              <span className="tabular-nums">{usage.idea_chars.toLocaleString("en-US")} characters</span>
            </li>
          </ul>
        </section>
        <p className="text-ink-secondary">Backtests run one at a time. Start a second and you are taken to the one already running.</p>
        </>}
        <Disclaimer />
      </div>
    </div>
  );
}
