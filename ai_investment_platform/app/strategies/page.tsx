import { notFound } from "next/navigation";

import { SampleLabel } from "@/components/SampleLabel";
import { StrategiesSection } from "@/components/StrategiesSection";
import { fetchStrategies, SAMPLES_ON } from "@/lib/queries";
import { toListRow } from "@/lib/strategyRows";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

export default async function StrategiesPage({
  searchParams,
}: {
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  if (!SAMPLES_ON) notFound(); // until the backend is ready
  const { sample } = await searchParams;
  // ?sample=empty shows the empty state while only sample rows exist.
  const rows = sample === "empty" ? [] : (await fetchStrategies(await createClient())).map(toListRow);

  return (
    <div className="mx-auto grid w-full max-w-[2200px] gap-6 px-5 py-6 min-[900px]:px-10">
      <div className="grid justify-items-start gap-3">
        <SampleLabel />
        <h1 className="text-4xl font-semibold leading-tight tracking-tight min-[900px]:text-5xl">My strategies</h1>
      </div>
      <StrategiesSection rows={rows} headingId="list" hideHeading />
    </div>
  );
}
