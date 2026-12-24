import Link from "next/link";

import { APP_SECONDARY } from "@/components/AuthCard";
import { Disclaimer } from "@/components/Disclaimer";
import { StrategyList } from "@/components/StrategyList";
import type { ListRow } from "@/lib/strategyRows";

// Section 1 of the approved pages: the list, or the empty state. Used on Home and on /strategies.
export function StrategiesSection({ rows, headingId, hideHeading = false }: { rows: ListRow[]; headingId: string; hideHeading?: boolean }) {
  if (rows.length === 0) {
    return (
      <section className="rounded-2xl border border-line bg-card p-5" aria-labelledby={headingId}>
        <h2 id={headingId} className="font-semibold">
          No strategies yet
        </h2>
        <p className="mt-1 max-w-prose text-ink-secondary">
          Write a trading idea in plain English. Agentum turns it into exact rules, runs them on past prices, and compares the
          result with SPY, a fund that tracks the S&amp;P 500.
        </p>
        <Link href="/new" className={`${APP_SECONDARY} mt-4`}>
          Test your first idea
        </Link>
      </section>
    );
  }
  return (
    <section className="grid gap-4" aria-labelledby={headingId}>
      <h2 id={headingId} className={`text-base font-semibold ${hideHeading ? "sr-only" : ""}`}>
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
