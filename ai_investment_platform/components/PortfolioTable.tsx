"use client";

import { Trash2 } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { apiFetch, errorMessage } from "@/lib/api";
import type { DailyPrice, Position } from "@/lib/types";

function TickerAvatar({ ticker }: { ticker: string }) {
  return (
    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-neutral-surface text-sm font-semibold text-ink-secondary">
      {ticker.slice(0, 2)}
    </div>
  );
}

function ValueCell({ position, price }: { position: Position; price: DailyPrice | null }) {
  if (!price) {
    return <div className="min-w-28 text-right text-xs text-ink-muted">No price yet</div>;
  }
  const marketValue = position.shares * price.close;
  const costValue = position.shares * position.cost_basis;
  const gainPct = ((marketValue - costValue) / costValue) * 100;

  return (
    <div className="min-w-28 text-right">
      <p className="text-sm font-medium">
        ${marketValue.toLocaleString("en-US", { maximumFractionDigits: 0 })}
      </p>
      <p className={`text-xs ${gainPct >= 0 ? "text-good" : "text-critical"}`}>
        {gainPct >= 0 ? "+" : ""}
        {gainPct.toFixed(1)}%
      </p>
    </div>
  );
}

export function PortfolioTable({
  positions,
  latestPrices,
  companyNames,
}: {
  positions: Position[];
  latestPrices: Record<string, DailyPrice>;
  companyNames: Record<string, string>;
}) {
  const router = useRouter();
  const [removing, setRemoving] = useState<Set<string>>(new Set());
  const [errors, setErrors] = useState<Record<string, string>>({});

  async function handleRemove(position: Position) {
    if (!window.confirm(`Remove ${position.ticker} from your holdings?`)) return;
    setErrors((prev) => ({ ...prev, [position.ticker]: "" }));
    setRemoving((prev) => new Set(prev).add(position.id));
    try {
      const res = await apiFetch(`/positions/${position.id}`, { method: "DELETE" });
      if (!res.ok) throw new Error(`Request failed (${res.status})`);
      router.refresh();
    } catch (err) {
      setErrors((prev) => ({
        ...prev,
        [position.ticker]: errorMessage(err, "Couldn't remove this position."),
      }));
    } finally {
      setRemoving((prev) => {
        const next = new Set(prev);
        next.delete(position.id);
        return next;
      });
    }
  }

  return (
    <div className="overflow-hidden rounded-2xl border border-line bg-card">
      {positions.map((position, i) => (
        <div
          key={position.id}
          className={`flex flex-wrap items-center gap-4 px-5 py-4 transition-colors hover:bg-card-hover ${i > 0 ? "border-t border-line" : ""}`}
        >
          <TickerAvatar ticker={position.ticker} />

          <Link href={`/ticker/${position.ticker}`} className="min-w-32">
            <p className="text-sm font-semibold">{position.ticker}</p>
            <p className="truncate text-xs text-ink-muted">
              {companyNames[position.ticker] ?? position.ticker}
            </p>
            <p className="text-xs text-ink-muted">
              {position.shares} sh · ${position.cost_basis.toLocaleString("en-US")} avg
            </p>
          </Link>

          <div className="flex-1" />

          <ValueCell position={position} price={latestPrices[position.ticker] ?? null} />

          <button
            type="button"
            onClick={() => handleRemove(position)}
            disabled={removing.has(position.id)}
            aria-label={`Remove ${position.ticker}`}
            className="inline-flex size-11 items-center justify-center rounded-full text-ink-muted hover:text-critical disabled:opacity-50"
          >
            <Trash2 size={20} aria-hidden="true" />
          </button>

          {errors[position.ticker] ? (
            <p role="alert" className="w-full text-xs text-critical">
              {errors[position.ticker]}
            </p>
          ) : null}
        </div>
      ))}
    </div>
  );
}
