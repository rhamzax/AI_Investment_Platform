"use client";

import Link from "next/link";
import { useState } from "react";

import { APP_PRIMARY, APP_SECONDARY } from "@/components/AuthCard";
import { Disclaimer } from "@/components/Disclaimer";
import { LineChart } from "@/components/LineChart";
import { LoadError, Loading } from "@/components/Notices";
import { placedMessage } from "@/components/OrderForm";
import { SpyPair } from "@/components/SpyPair";
import { Badge, ROW } from "@/components/StockRow";
import { apiFetch, errorMessage } from "@/lib/api";
import type { AccountHistory, Order, PaperAccount, StockDetail } from "@/lib/brokerTypes";
import { day, plainNumber, signedPercent, signedUsd, toneUsd, usd2 } from "@/lib/format";
import { detailText, NETWORK_ERROR } from "@/lib/m1Api";
import { useApi } from "@/lib/useApi";

const CARD = "overflow-hidden rounded-2xl border border-line bg-card divide-y divide-line";

// "Buy 2.5 shares" or "Sell $250.00", then the order type.
function orderTitle(o: Order) {
  const amount = o.shares ? `${plainNumber(o.shares)} shares` : usd2(o.dollars);
  return `${o.side === "buy" ? "Buy" : "Sell"} ${o.ticker}, ${amount}`;
}

function Waiting({ orders, onChanged }: { orders: Order[]; onChanged: () => void }) {
  const [busy, setBusy] = useState<string | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  // Only the stock route says whether the market is open, and it is open for every stock at once: ask about the first waiting order's.
  const first = orders[0]?.ticker;
  const market = useApi<StockDetail>(first ? `/market/stocks/${encodeURIComponent(first)}` : null);
  const marketOpen = market.data?.market_open ?? null;

  async function cancel(o: Order) {
    setBusy(o.id);
    setErrors((e) => ({ ...e, [o.id]: "" }));
    let message = "";
    try {
      const res = await apiFetch(`/paper/orders/${o.id}`, { method: "DELETE" });
      if (!res.ok) message = detailText(await res.json().catch(() => ({})), "We couldn't cancel this order. Try again.");
    } catch (err) {
      message = errorMessage(err, NETWORK_ERROR);
    }
    setBusy(null);
    setErrors((e) => ({ ...e, [o.id]: message }));
    onChanged(); // also after a refusal: an order that already filled moves to past orders
  }

  return (
    <section aria-labelledby="waiting" className="grid gap-2">
      <h2 id="waiting" className="text-base font-semibold">
        Waiting orders
      </h2>
      {orders.length === 0 ? (
        <p className="rounded-2xl border border-line bg-card p-5 text-ink-secondary">No orders are waiting.</p>
      ) : (
        <ul className={CARD}>
          {orders.map((o) => (
            <li key={o.id} className="grid gap-1 px-4 py-3">
              <div className="flex items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="font-semibold">{orderTitle(o)}</p>
                  <p className="text-ink-secondary">{placedMessage(o, marketOpen)}</p>
                </div>
                <button type="button" onClick={() => cancel(o)} disabled={busy === o.id} aria-label={`Cancel order: ${orderTitle(o)}`} className={APP_SECONDARY}>
                  {busy === o.id ? "Cancelling…" : "Cancel"}
                </button>
              </div>
              {errors[o.id] ? (
                <p role="alert" className="text-critical">
                  {errors[o.id]}
                </p>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Past({ orders }: { orders: Order[] }) {
  return (
    <section aria-labelledby="past" className="grid gap-2">
      <h2 id="past" className="text-base font-semibold">
        Past orders
      </h2>
      {orders.length === 0 ? (
        <p className="rounded-2xl border border-line bg-card p-5 text-ink-secondary">Orders that filled or were cancelled show up here.</p>
      ) : (
        <ul className={CARD}>
          {orders.map((o) => (
            <li key={o.id} className="flex items-center justify-between gap-3 px-4 py-3">
              <div className="min-w-0">
                <p className="font-semibold">{orderTitle(o)}</p>
                <p className="text-ink-secondary">{placedMessage(o)}</p>
              </div>
              <p className="shrink-0 text-xs text-ink-secondary">{day(o.filled_on ?? o.placed_at)}</p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function PortfolioView() {
  const account = useApi<PaperAccount>("/paper/account");
  const history = useApi<AccountHistory>("/paper/account/history");
  const orders = useApi<{ orders: Order[] }>("/paper/orders");
  const a = account.data;

  const points = history.data?.points ?? [];
  const first = points[0];
  const last = points[points.length - 1];
  // SPY for the same dates as the history: $50,000 put into SPY on the first date.
  const spy = first && last && points.length > 1 && Number(first.spy) > 0 ? Number(last.spy) / Number(first.spy) - 1 : null;
  const mine = a ? Number(a.total_return_pct) / 100 : 0;
  const isNew = a && a.holdings.length === 0 && a.waiting.length === 0 && (orders.data?.orders.length ?? 0) === 0;
  const past = (orders.data?.orders ?? []).filter((o) => o.status !== "waiting");

  function changed() {
    account.refresh();
    history.refresh();
    orders.refresh();
  }

  return (
    <div className="mx-auto w-full max-w-5xl px-5 py-6 text-sm min-[900px]:px-6 min-[900px]:py-12">
      <h1 className="text-2xl font-semibold tracking-tight">Portfolio</h1>
      <p className="mt-1 text-ink-secondary">Practice money, so you can see how a stock behaves before you trust an idea.</p>

      {account.loading ? <div className="mt-6"><Loading rows={4} /></div> : null}
      {account.error ? <div className="mt-6"><LoadError message={account.error} onRetry={account.reload} /></div> : null}

      {a ? (
        <div className="mt-6 grid gap-8">
          <section aria-labelledby="total" className="grid gap-4">
            <div>
              <h2 id="total" className="text-ink-secondary">
                Total value
              </h2>
              <p className="text-3xl font-semibold tracking-tight tabular-nums">{usd2(a.total_value)}</p>
              <p className={`mt-1 font-semibold tabular-nums ${toneUsd(a.day_change)}`}>
                {signedUsd(a.day_change)} ({signedPercent(a.day_change_pct)}) <span className="font-normal text-ink-secondary">today</span>
              </p>
              {a.as_of ? <p className="mt-1 text-ink-secondary">As of {day(a.as_of)} close</p> : null}
            </div>
            <SpyPair label="Your account" strategy={mine} spy={spy} points={spy == null ? null : (mine - spy) * 100} />
            {first && last && points.length > 1 ? (
              <p className="text-ink-secondary">
                Both from {day(first.date)} to {day(last.date)}, starting with the same amount.
              </p>
            ) : (
              <p className="text-ink-secondary">The SPY comparison shows once there are two days of history.</p>
            )}
            {history.loading ? <div aria-busy="true" className="aspect-[640/220] animate-pulse rounded-2xl bg-neutral-surface" /> : null}
            {history.error ? <LoadError message={history.error} onRetry={history.reload} /> : null}
            {history.data ? (
              <LineChart
                label="Account value against SPY"
                points={points.map((p) => ({ date: p.date, value: Number(p.value), spy: Number(p.spy) }))}
              />
            ) : null}
          </section>

          {isNew ? (
            <section className="rounded-2xl border border-line bg-card p-5">
              <h2 className="font-semibold">You have {usd2(a.cash)} to start</h2>
              <p className="mt-1 max-w-prose text-ink-secondary">Find a company or fund and place your first order.</p>
              <Link href="/explore" className={`${APP_PRIMARY} mt-4`}>
                Go to Explore
              </Link>
            </section>
          ) : null}

          <section aria-labelledby="cash" className="flex items-center justify-between gap-3 rounded-2xl border border-line bg-card px-4 py-3">
            <h2 id="cash" className="font-semibold">
              Cash
            </h2>
            <p className="tabular-nums">
              {usd2(a.cash)}
              {a.available_cash !== a.cash ? <span className="text-ink-secondary"> ({usd2(a.available_cash)} free)</span> : null}
            </p>
          </section>

          <section aria-labelledby="hold" className="grid gap-2">
            <h2 id="hold" className="text-base font-semibold">
              Holdings
            </h2>
            {a.holdings.length === 0 ? (
              <p className="rounded-2xl border border-line bg-card p-5 text-ink-secondary">You don&rsquo;t own any stocks yet.</p>
            ) : (
              <ul className={CARD}>
                {a.holdings.map((h) => (
                  <li key={h.ticker}>
                    <Link href={`/ticker/${encodeURIComponent(h.ticker)}`} className={ROW}>
                      <Badge ticker={h.ticker} />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate font-semibold">{h.company_name}</span>
                        <span className="block text-xs text-ink-secondary">
                          {h.ticker} · {plainNumber(h.shares)} shares
                        </span>
                      </span>
                      <span className="shrink-0 text-right tabular-nums">
                        <span className="block font-semibold">{usd2(h.value)}</span>
                        <span className={`block text-xs ${toneUsd(h.total_return)}`}>
                          {signedUsd(h.total_return)} ({signedPercent(h.total_return_pct)})
                        </span>
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <Waiting orders={a.waiting} onChanged={changed} />
          {orders.loading ? <Loading rows={2} /> : null}
          {orders.error ? <LoadError message={orders.error} onRetry={orders.reload} /> : null}
          {orders.data ? <Past orders={past} /> : null}
          <Disclaimer />
        </div>
      ) : null}
    </div>
  );
}
