import Link from "next/link";

import { APP_PRIMARY } from "@/components/AuthCard";
import { NotSetUp } from "@/components/NotSetUp";
import { PortfolioChart } from "@/components/PortfolioChart";
import { StrategiesSection } from "@/components/StrategiesSection";
import {
  buildPortfolioSeries,
  fetchDailyPrices,
  fetchStrategies,
  fetchTopMemosByConfidence,
  latestPriceByTicker,
  read,
} from "@/lib/queries";
import { toListRow } from "@/lib/strategyRows";
import { createClient } from "@/lib/supabase/server";
import type { Position } from "@/lib/types";

export const dynamic = "force-dynamic";

const CARD = "overflow-hidden rounded-2xl border border-line bg-card";
const ROW = "flex min-h-11 items-center gap-3 px-5 py-3 transition-colors hover:bg-card-hover";

// Home is the overview: what you hold and what you have tested. Writing an idea happens on /new.
export default async function HomePage() {
  const db = await createClient();
  const [held, loaded, researched] = await Promise.all([
    db.from("positions").select("*").order("ticker"),
    read(async () => (await fetchStrategies(db)).map(toListRow)),
    fetchTopMemosByConfidence(db, 5),
  ]);
  if (held.error) throw new Error(held.error.message);
  const positions = (held.data ?? []) as Position[];
  const prices = await fetchDailyPrices(db, positions.map((p) => p.ticker));
  const latest = latestPriceByTicker(prices);
  const rows = loaded.ready ? loaded.data : [];

  return (
    <div className="mx-auto w-full max-w-6xl px-5 py-6 text-sm min-[900px]:px-6 min-[900px]:py-12">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Home</h1>
          <p className="mt-1 text-ink-secondary">Test trading ideas on past prices before you trust them.</p>
        </div>
        <Link href="/new" className={APP_PRIMARY}>
          New test
        </Link>
      </div>

      <div className="mt-6 grid items-start gap-6 min-[1100px]:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="grid min-w-0 gap-6">
          {positions.length > 0 ? <PortfolioChart points={buildPortfolioSeries(positions, prices)} /> : null}
          {loaded.ready ? <StrategiesSection rows={rows} headingId="home-list" /> : <NotSetUp />}
        </div>

        <aside className="grid gap-6">
          <section aria-labelledby="home-holdings" className={CARD}>
            <div className="flex items-center justify-between ps-5 pe-3 pt-2">
              <h2 id="home-holdings" className="font-semibold">Holdings</h2>
              <Link href="/holdings" className="inline-flex min-h-11 items-center px-2 text-xs text-ink-secondary hover:text-ink">
                {positions.length > 0 ? "See all" : "Add a holding"}
              </Link>
            </div>
            {positions.length === 0 ? <p className="px-5 pb-5 text-ink-secondary">Nothing here yet.</p> : null}
            {positions.slice(0, 6).map((p) => {
              const price = latest[p.ticker];
              const gain = price ? (price.close / p.cost_basis - 1) * 100 : null;
              return (
                <Link key={p.id} href={`/ticker/${p.ticker}`} className={`${ROW} border-t border-line`}>
                  <span className="flex-1 font-semibold">{p.ticker}</span>
                  <span className="text-end tabular-nums">
                    {price ? `$${price.close.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : "No price yet"}
                    {gain !== null && Number.isFinite(gain) ? (
                      <span className={`block text-xs ${gain >= 0 ? "text-good" : "text-critical"}`}>
                        {gain >= 0 ? "+" : ""}
                        {gain.toFixed(1)}% since bought
                      </span>
                    ) : null}
                  </span>
                </Link>
              );
            })}
          </section>

          {researched.length > 0 ? (
            <section aria-labelledby="home-research" className={CARD}>
              <div className="flex items-center justify-between ps-5 pe-3 pt-2">
                <h2 id="home-research" className="font-semibold">Research</h2>
                <Link href="/explore" className="inline-flex min-h-11 items-center px-2 text-xs text-ink-secondary hover:text-ink">
                  See all
                </Link>
              </div>
              {researched.map((m) => (
                <Link key={m.id} href={`/ticker/${m.ticker}`} className={`${ROW} border-t border-line`}>
                  <span className="min-w-0 flex-1">
                    <span className="block font-semibold">{m.ticker}</span>
                    <span className="block truncate text-xs text-ink-muted">{m.company_name}</span>
                  </span>
                  <span className="text-xs capitalize text-ink-secondary">{m.verdict}</span>
                </Link>
              ))}
            </section>
          ) : null}
        </aside>
      </div>
    </div>
  );
}
