import Link from "next/link";
import { notFound } from "next/navigation";

import { ChangeNumber } from "@/components/ChangeNumber";
import { Disclaimer } from "@/components/Disclaimer";
import { NotSetUp } from "@/components/NotSetUp";
import { fetchStrategyDetail, read } from "@/lib/queries";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

export default async function EditRulesPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const loaded = await read(async () => fetchStrategyDetail(await createClient(), id));
  if (loaded.ready && !loaded.data) notFound();
  const latest = loaded.ready ? loaded.data!.versions[0].version : null;

  return (
    <div className="mx-auto grid w-full max-w-[1160px] gap-6 px-5 py-6 min-[900px]:px-10">
      <div className="grid justify-items-start gap-3">
        <Link href={`/strategies/${id}`} className="inline-flex min-h-11 items-center underline underline-offset-4">
          Cancel
        </Link>
        <h1 className="text-4xl font-semibold leading-tight tracking-tight min-[900px]:text-5xl">Edit rules</h1>
      </div>
      <div className="grid max-w-xl gap-6">
        {latest ? (
          <>
            <p className="rounded-2xl bg-neutral-surface px-4 py-3">
              Saving makes version {latest.version + 1}. Version {latest.version} stays as it is. Version{" "}
              {latest.version + 1} needs its own backtest.
            </p>
            <ChangeNumber strategyId={id} baseVersion={latest.version} spec={latest.spec} />
          </>
        ) : (
          <NotSetUp />
        )}
        <Disclaimer />
      </div>
    </div>
  );
}
