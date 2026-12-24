import Link from "next/link";
import { notFound } from "next/navigation";

import { ChangeNumber } from "@/components/ChangeNumber";
import { Disclaimer, SampleLabel } from "@/components/SampleLabel";
import { fetchStrategyDetail, SAMPLES_ON } from "@/lib/queries";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

export default async function EditRulesPage({ params }: { params: Promise<{ id: string }> }) {
  if (!SAMPLES_ON) notFound(); // until the backend is ready
  const { id } = await params;
  const detail = await fetchStrategyDetail(await createClient(), id);
  if (!detail) notFound();
  const latest = detail.versions[0].version;

  return (
    <div className="mx-auto grid w-full max-w-[1160px] gap-6 px-5 py-6 min-[900px]:px-10">
      <div className="grid justify-items-start gap-3">
        <Link href={`/strategies/${id}`} className="inline-flex min-h-11 items-center underline underline-offset-4">
          Cancel
        </Link>
        <SampleLabel />
        <h1 className="text-4xl font-semibold leading-tight tracking-tight min-[900px]:text-5xl">Edit rules</h1>
      </div>
      <div className="grid max-w-xl gap-6">
        <p className="rounded-2xl bg-neutral-surface px-4 py-3">
          Saving makes version {latest.version + 1}. Version {latest.version} stays as it is. Version {latest.version + 1}{" "}
          needs a new backtest before you can paper trade it.
        </p>
        <ChangeNumber strategyId={id} baseVersion={latest.version} spec={latest.spec} sample={SAMPLES_ON} />
        <Disclaimer />
      </div>
    </div>
  );
}
