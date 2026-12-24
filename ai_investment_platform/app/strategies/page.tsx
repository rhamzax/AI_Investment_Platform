import Link from "next/link";

import { APP_PRIMARY } from "@/components/AuthCard";
import { ImproveBanner } from "@/components/ImproveSection";
import { NotSetUp } from "@/components/NotSetUp";
import { StrategiesSection } from "@/components/StrategiesSection";
import { fetchStrategies, read } from "@/lib/queries";
import { toListRow } from "@/lib/strategyRows";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

export default async function StrategiesPage() {
  const loaded = await read(async () => (await fetchStrategies(await createClient())).map(toListRow));

  return (
    <div className="mx-auto grid w-full max-w-5xl gap-6 px-5 py-6 text-sm min-[900px]:px-6 min-[900px]:py-12">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-semibold tracking-tight">My strategies</h1>
        <Link href="/new" className={APP_PRIMARY}>
          New test
        </Link>
      </div>
      <ImproveBanner />
      {loaded.ready ? <StrategiesSection rows={loaded.data} headingId="list" hideHeading /> : <NotSetUp />}
    </div>
  );
}
