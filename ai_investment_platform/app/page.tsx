import { IdeaForm } from "@/components/IdeaForm";
import { SampleLabel } from "@/components/SampleLabel";
import { StrategiesSection } from "@/components/StrategiesSection";
import { fetchStrategies, SAMPLES_ON } from "@/lib/queries";
import { toListRow } from "@/lib/strategyRows";
import { createClient } from "@/lib/supabase/server";

import HoldingsPage from "./holdings/page";

export const dynamic = "force-dynamic";

// Home: the idea box, then the strategies list. Plain, made only of the approved parts.
export default async function HomePage() {
  // Production keeps showing Holdings until the strategy backend is ready.
  if (!SAMPLES_ON) return HoldingsPage();

  const rows = (await fetchStrategies(await createClient())).map(toListRow);
  return (
    <div className="mx-auto grid w-full max-w-[1160px] gap-10 px-5 py-6 min-[900px]:px-10">
      <div className="grid justify-items-start gap-3">
        <SampleLabel />
        <h1 className="text-4xl font-semibold leading-tight tracking-tight min-[900px]:text-5xl">Describe an idea</h1>
      </div>
      <div className="max-w-xl">
        <IdeaForm blocked={null} sample />
      </div>
      <StrategiesSection rows={rows} headingId="home-list" />
    </div>
  );
}
