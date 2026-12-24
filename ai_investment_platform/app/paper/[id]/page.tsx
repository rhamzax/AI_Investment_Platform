import Link from "next/link";
import { notFound } from "next/navigation";

import { PaperActions } from "@/components/PaperActions";
import { Disclaimer, SampleLabel } from "@/components/SampleLabel";
import { fetchPaper, SAMPLES_ON } from "@/lib/queries";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

const H2 = "text-sm font-semibold uppercase tracking-wide text-ink-secondary";

// Sample rows only: paper trading has no backend yet. Every figure is a stored string, none is worked out here.
export default async function PaperPage({ params }: { params: Promise<{ id: string }> }) {
  if (!SAMPLES_ON) notFound();
  const { id } = await params;
  const p = await fetchPaper(await createClient(), id);
  if (!p) notFound();
  const paused = p.state === "paused_loss";

  return (
    <div className="mx-auto grid w-full max-w-[1160px] gap-6 px-5 py-6 min-[900px]:px-10">
      <div className="grid justify-items-start gap-3">
        <Link href="/strategies" className="inline-flex min-h-11 items-center underline underline-offset-4">
          Back to my strategies
        </Link>
        <SampleLabel />
        <h1 className="text-4xl font-semibold leading-tight tracking-tight min-[900px]:text-5xl">{p.name}</h1>
      </div>

      <div className="grid max-w-xl gap-6">
        {paused ? (
          <>
            <div role="status" className="grid gap-1 rounded-2xl bg-critical-surface px-4 py-3">
              <p className="font-semibold">Paused by the 20% loss stop</p>
              <p>
                Any strategy that falls 20% from its highest value is paused. No new orders will be placed. The stocks it holds stay
                as they are.
              </p>
            </div>
            <div className="grid gap-1">
              <p className="text-sm text-ink-secondary">Pretend money</p>
              <p className="text-5xl font-bold tabular-nums">{p.value}</p>
              <p>
                <span className="font-semibold tabular-nums text-critical">▼ {p.loss}</span>{" "}
                <span className="text-ink-secondary">from its high of {p.high}</span>
              </p>
              <p className="text-ink-secondary">
                Paused {p.paused_on}. SPY since the start: <span className="font-semibold tabular-nums text-good">▲ {p.spy_since}</span>
              </p>
            </div>
            <section aria-labelledby="holding" className="grid gap-2">
              <h2 id="holding" className={H2}>
                Holding
              </h2>
              <ul className="divide-y divide-line">
                {p.positions.map((h) => (
                  <li key={h.ticker} className="flex min-h-14 items-center justify-between gap-4 py-2">
                    <span className="grid">
                      <span className="font-semibold">{h.ticker}</span>
                      <span className="text-sm text-ink-secondary">{h.shares} shares</span>
                    </span>
                    <span className="grid text-end tabular-nums">
                      <span>{h.value}</span>
                      <span className="text-sm text-critical">{h.change}</span>
                    </span>
                  </li>
                ))}
              </ul>
            </section>
          </>
        ) : (
          <section aria-labelledby="orders" className="grid gap-3">
            <h2 id="orders" className={H2}>
              Orders
            </h2>
            {p.orders.filter((o) => o.status === "waiting").map((o) => (
              <div key={o.title} className="grid gap-2 rounded-2xl bg-card p-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold">{o.title}</span>
                  <span className="rounded-full bg-neutral-surface px-2.5 py-0.5 text-xs font-semibold">Waiting for price</span>
                </div>
                <p className="text-ink-secondary">
                  <strong className="text-ink">Why:</strong> {o.why}
                </p>
                <p className="text-ink-secondary">
                  <strong className="text-ink">Why it’s waiting:</strong> {o.why_waiting}
                </p>
              </div>
            ))}
            <ul className="divide-y divide-line">
              {p.orders.filter((o) => o.status === "filled").map((o) => (
                <li key={o.title} className="flex min-h-14 items-center justify-between gap-4 py-2">
                  <span className="grid">
                    <span className="font-semibold">{o.title}</span>
                    <span className="text-sm text-ink-secondary">{o.detail}</span>
                  </span>
                  <span className="grid text-end tabular-nums">
                    <span>{o.price}</span>
                    <span className="text-sm text-ink-secondary">filled</span>
                  </span>
                </li>
              ))}
            </ul>
          </section>
        )}

        <PaperActions state={p.state} strategyId={p.strategy_id} />
        <p className="text-sm text-ink-secondary">Pretend money only.</p>
        <Disclaimer />
      </div>
    </div>
  );
}
