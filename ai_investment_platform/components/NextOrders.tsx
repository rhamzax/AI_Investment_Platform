"use client";

import { useState } from "react";

import { day, usd2 } from "@/lib/format";
import type { NextOrder, NextOrders as NextOrdersData } from "@/lib/m1Types";

const DAY_MS = 864e5;

// The orders are stored with the test and never recomputed (docs/design/M1-24.md). They are old when the route
// says so, or when their date is more than 5 days back (a long weekend still counts as fresh).
// shortcut: the 5-day rule guesses at holidays, drop it once the route always sends `stale`.
const isStale = (o: NextOrdersData, now: number) => o.stale ?? now - Date.parse(`${o.for_after.slice(0, 10)}T00:00:00Z`) > 5 * DAY_MS;

function Order({ side, order }: { side: "buy" | "sell"; order: NextOrder | null | undefined }) {
  const title = side === "buy" ? "Buy" : "Sell";
  return (
    <div className="grid content-start gap-1 rounded-2xl border border-line bg-card p-4">
      <h3 className="font-semibold">{title}</h3>
      {order ? (
        <>
          {/* "why" is written by the backtester: plain text only */}
          <p className="text-base tabular-nums">
            {order.shares.toLocaleString("en-US")} {order.shares === 1 ? "share" : "shares"}, if the price {side === "buy" ? "falls to" : "rises to"}{" "}
            {usd2(order.limit)}
          </p>
          {order.why ? <p className="text-ink-secondary">{order.why}</p> : null}
        </>
      ) : (
        <p className="text-ink-secondary">No {side} order for that day.</p>
      )}
    </div>
  );
}

export function NextOrders({ orders }: { orders: NextOrdersData | null }) {
  const [now] = useState(() => Date.now());
  if (!orders) return <p className="text-ink-secondary">No orders were saved for the next trading day.</p>;
  const ok = (orders.status ?? "ok") === "ok";
  return (
    <section aria-labelledby="next-orders" className="grid gap-3">
      <h2 id="next-orders" className="text-base font-semibold">
        {"Simulated orders for the next trading day in this test's pretend account. This is not advice, and Agentum never places real orders."}
      </h2>
      <p className="text-ink-secondary">For the trading day after {day(orders.for_after)}. Each order lasts that one day.</p>
      {isStale(orders, now) ? <p className="font-semibold">These are out of date. Run the test again for new ones.</p> : null}
      {ok ? (
        <div className="grid gap-3 min-[600px]:grid-cols-2">
          <Order side="buy" order={orders.buy} />
          <Order side="sell" order={orders.sell} />
        </div>
      ) : (
        <p className="rounded-2xl border border-line bg-card p-4">The method set no orders for that day.</p>
      )}
    </section>
  );
}
