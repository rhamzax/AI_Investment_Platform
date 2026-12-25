import { Activity } from "lucide-react";
import Link from "next/link";

import { ImproveStart, StopKeepButton } from "@/components/ImproveActions";
import { createClient } from "@/lib/supabase/server";
import { day } from "@/lib/format";
import { fetchImproveOverview, fetchRunningImprove, read } from "@/lib/queries";

export function ImproveNotSetUp() {
  return (
    <section role="status" className="grid gap-1 rounded-2xl border border-line bg-card p-5">
      <h2 className="text-base font-semibold">Improving isn’t set up yet</h2>
      <p className="text-ink-secondary">The database is missing the tables the improving agent needs. Everything else works.</p>
    </section>
  );
}

// "Improve this strategy", on a tested version. Missing tables show the same plain notice as the rest of the app.
export async function ImproveSection({ strategyId, version }: { strategyId: string; version: number }) {
  const loaded = await read(async () => fetchImproveOverview(await createClient(), strategyId));
  if (!loaded.ready) {
    return <ImproveNotSetUp />;
  }
  const { runs, keepId, tried } = loaded.data;
  return (
    <section aria-labelledby="improve" className="grid gap-4 rounded-2xl border border-line bg-card p-5">
      <h2 id="improve" className="text-base font-semibold">
        Improve this strategy
      </h2>
      <p className="max-w-xl">
        An agent suggests one rule change at a time and tests it. It never changes your version, and a run stops at 50 cents of AI use.
        It looks for changes that would have done better on past dates. That says nothing about what a version will do next.
      </p>
      <ul className="grid max-w-xl list-disc gap-1 ps-5 text-ink-secondary">
        <li>
          <span className="font-semibold text-ink">Run once:</span> up to 6 rounds, then it stops.
        </li>
        <li>
          <span className="font-semibold text-ink">Keep improving:</span> works each day until you stop it. It only saves suggestions.
        </li>
      </ul>
      <p className="max-w-xl">
        <span className="font-semibold">Versions tried on this strategy: {tried}.</span>{" "}
        <span className="text-ink-secondary">The more you try, the more likely one looks good by luck.</span>
      </p>
      <ImproveStart strategyId={strategyId} version={version} keepOn={!!keepId} />
      {keepId ? (
        <div className="grid gap-2">
          <p className="text-ink-secondary">Keep improving is on. It works each day and only saves suggestions.</p>
          <StopKeepButton keepId={keepId} />
        </div>
      ) : null}
      {runs.length > 0 ? (
        <div className="grid gap-1">
          <h3 className="font-semibold">Earlier runs</h3>
          <ul className="grid divide-y divide-line">
            {runs.slice(0, 5).map((r) => (
              <li key={r.id}>
                <Link href={`/strategies/${strategyId}/improve/${r.id}`} className="flex min-h-11 items-center justify-between gap-3 underline-offset-4 hover:underline">
                  <span>{day(r.created_at)}{r.keep_id ? " · Keep improving" : ""}</span>
                  <span className="text-ink-secondary">{LABEL[r.status]}</span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}

const LABEL = { running: "Running", done: "Finished", failed: "Failed", stopped: "Stopped" };


// One line on Home and Strategies when a run is going. A missing table shows nothing here: the page's own notice covers it.
export async function ImproveBanner() {
  const loaded = await read(async () => fetchRunningImprove(await createClient()));
  if (!loaded.ready || !loaded.data) return null;
  return (
    <Link
      href={`/strategies/${loaded.data.strategy_id}/improve/${loaded.data.id}`}
      className="flex min-h-11 items-center gap-3 rounded-2xl border border-line bg-card px-5 py-3 hover:bg-card-hover"
    >
      <Activity size={20} strokeWidth={2} aria-hidden="true" className="shrink-0" />
      <span>An agent is improving one of your strategies now. See how it is going.</span>
    </Link>
  );
}
