"use client";

import { useEffect, useRef } from "react";

const CAN: [string, [string, string][]][] = [
  ["Trends", [
    ["Uptrend", "price is above its 200-day average"],
    ["Moving average", "the average close over the last N days"],
    ["EMA", "an average that counts recent days more"],
    ["Momentum", "rising and above its average"],
  ]],
  ["Levels", [
    ["Support", "a price the stock tends to stop falling at"],
    ["Resistance", "a price the stock tends to stop rising at"],
    ["Breakout", "price closes above its recent high"],
    ["Consolidation", "price stays in a narrow range"],
  ]],
  ["Signals", [
    ["RSI", "how hard a stock has risen or fallen lately"],
    ["Oversold", "RSI below 30"],
    ["Gap up or down", "today's open is far from yesterday's close"],
    ["Volume spike", "far more shares traded than usual"],
  ]],
  ["Timing", [
    ["Overnight", "buy at the close, sell at the next open"],
    ["Day trade", "buy at the open, sell at the close"],
    ["Swing trade", "hold for several days"],
  ]],
  ["Exits", [
    ["Stop loss", "sell if the price falls a set percent"],
    ["Take profit", "sell once the gain reaches a set percent"],
    ["A set number of days", "sell after holding that long"],
  ]],
];
const CANNOT = [
  "Minute-by-minute trading and scalping",
  "Pre-market and after-hours prices",
  "Shorting, leverage, options and futures",
  "Company reports, P/E and news",
  "Weekly or monthly schedules",
];

// What an idea can be made of. Matches the lists in backend/strategy/spec.py. Collapsed by default so the idea box stays on the first phone screen.
// At 900 px and up it is open: CSS (data-auto in globals.css) shows it from the first paint, then this opens it for real so nothing moves.
export function NextSteps({ open = false }: { open?: boolean }) {
  const ref = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (window.matchMedia("(min-width: 900px)").matches) el.open = true;
    el.removeAttribute("data-auto");
  }, []);
  return (
    <details ref={ref} open={open} data-auto="" className="rounded-2xl border border-line bg-card">
      <summary className="flex min-h-11 cursor-pointer items-center px-5 font-semibold">What you can use</summary>
      <div className="grid gap-5 px-5 pb-5">
        {CAN.map(([group, items]) => (
          <section key={group} aria-label={group} className="grid gap-2">
            <h3 className="font-semibold">{group}</h3>
            <dl className="grid gap-2">
              {items.map(([name, text]) => (
                <div key={name}>
                  <dt>{name}</dt>
                  <dd className="text-xs text-ink-secondary">{text}</dd>
                </div>
              ))}
            </dl>
          </section>
        ))}
        <p className="text-xs text-ink-secondary">Gaps are seen at the close and bought at the next open.</p>
        <section aria-labelledby="cannot" className="grid gap-2 border-t border-line pt-5">
          <h3 id="cannot" className="font-semibold">Not yet</h3>
          <ul className="grid gap-1 text-xs text-ink-secondary">
            {CANNOT.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </section>
      </div>
    </details>
  );
}
