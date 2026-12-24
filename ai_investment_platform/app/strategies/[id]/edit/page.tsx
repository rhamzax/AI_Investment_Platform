import Link from "next/link";
import { notFound } from "next/navigation";

import { APP_SECONDARY } from "@/components/AuthCard";
import { ChangeNumber } from "@/components/ChangeNumber";
import { Disclaimer } from "@/components/Disclaimer";
import { NotSetUp } from "@/components/NotSetUp";
import { isCore } from "@/lib/coreSpec";
import { fetchStrategyDetail, read } from "@/lib/queries";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

export default async function EditRulesPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const loaded = await read(async () => fetchStrategyDetail(await createClient(), id));
  if (loaded.ready && !loaded.data) notFound();
  const detail = loaded.ready ? loaded.data! : null;
  const latest = detail?.versions[0].version ?? null;

  return (
    <div className="mx-auto grid w-full max-w-5xl gap-6 px-5 py-6 text-sm min-[900px]:px-6 min-[900px]:py-12">
      <div className="grid justify-items-start gap-3">
        <Link href={`/strategies/${id}`} className="inline-flex min-h-11 items-center underline underline-offset-4">
          Back to {detail ? detail.strategy.name : "the strategy"}
        </Link>
        <h1 className="text-2xl font-semibold tracking-tight">Edit rules</h1>
        {detail && latest ? (
          <>
            {/* the name is the user's text: plain text only */}
            <p className="text-base font-semibold">{detail.strategy.name}</p>
            <p className="text-ink-secondary">
              Saving makes version {latest.version + 1}. Version {latest.version} stays as it is.
            </p>
          </>
        ) : null}
      </div>
      <div className="grid items-start gap-8 min-[1100px]:grid-cols-[minmax(0,1fr)_18rem]">
        <div className="grid max-w-2xl gap-6">
          {latest ? (
            <ChangeNumber key={latest.version} strategyId={id} baseVersion={latest.version} spec={latest.spec} rulesText={latest.rules_text} />
          ) : (
            <NotSetUp />
          )}
          <Disclaimer />
        </div>
        {/* The Strategist does not know Core Position, so a bigger change is not offered there. */}
        {latest && !isCore(latest.spec) ? (
          <aside className="grid gap-3 rounded-2xl border border-line bg-card p-5">
            <h2 className="font-semibold">Want a bigger change?</h2>
            <p className="text-ink-secondary">Describe it in your own words and the Strategist rewrites the rules.</p>
            <Link href={`/new?from=${encodeURIComponent(id)}`} className={APP_SECONDARY}>
              Describe it instead
            </Link>
          </aside>
        ) : null}
      </div>
    </div>
  );
}
