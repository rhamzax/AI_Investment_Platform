import { NotSetUp } from "@/components/NotSetUp";
import { StrategiesSection } from "@/components/StrategiesSection";
import { fetchStrategies, read } from "@/lib/queries";
import { toListRow } from "@/lib/strategyRows";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

export default async function StrategiesPage() {
  const loaded = await read(async () => (await fetchStrategies(await createClient())).map(toListRow));

  return (
    <div className="mx-auto grid w-full max-w-[2200px] gap-6 px-5 py-6 min-[900px]:px-10">
      <h1 className="text-4xl font-semibold leading-tight tracking-tight min-[900px]:text-5xl">My strategies</h1>
      {loaded.ready ? <StrategiesSection rows={loaded.data} headingId="list" hideHeading /> : <NotSetUp />}
    </div>
  );
}
