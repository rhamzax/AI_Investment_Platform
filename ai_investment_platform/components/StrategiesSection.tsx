import Link from "next/link";

import { PRIMARY_BTN } from "@/components/AuthCard";
import { Disclaimer } from "@/components/SampleLabel";
import { StrategyList } from "@/components/StrategyList";
import type { ListRow } from "@/lib/strategyRows";

// Section 1 of the approved pages: the list, or the empty state. Used on Home and on /strategies.
export function StrategiesSection({ rows, headingId, hideHeading = false }: { rows: ListRow[]; headingId: string; hideHeading?: boolean }) {
  if (rows.length === 0) {
    return (
      <section className="grid max-w-md gap-4" aria-labelledby={headingId}>
        <h2 id={headingId} className="text-2xl font-semibold">
          No strategies yet
        </h2>
        <p className="text-ink-secondary">
          Describe a trading idea in plain English. We turn it into rules, then test them on past prices.
        </p>
        <Link href="/new" className={`${PRIMARY_BTN} sm:max-w-xs`}>
          Describe an idea
        </Link>
        <p className="text-sm text-ink-secondary">
          Or try: &ldquo;Buy SPY when it closes above its 200-day average&rdquo;
        </p>
        <Disclaimer />
      </section>
    );
  }
  return (
    <section className="grid gap-4" aria-labelledby={headingId}>
      <h2 id={headingId} className={`text-2xl font-semibold tracking-tight ${hideHeading ? "sr-only" : ""}`}>
        My strategies
      </h2>
      <StrategyList rows={rows} />
      <p className="text-sm text-ink-secondary">
        The backtest return is for the dates the rules were built on. The held-out dates are the fairer look.
      </p>
      <Disclaimer />
    </section>
  );
}
