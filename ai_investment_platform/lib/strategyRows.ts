import type { BacktestRow, StrategySummary } from "@/lib/m1Types";

export type Status = "tested" | "running" | "failed" | "draft";

export const STATUS_LABEL: Record<Status, string> = {
  tested: "Tested",
  running: "Test running",
  failed: "Test failed",
  draft: "Draft",
};

export const statusOf = (t: BacktestRow | null): Status => (!t ? "draft" : t.status === "done" ? "tested" : t.status);

// Both lines of the small chart, thinned to about 40 points each. Plain numbers, so a client component can take them.
export type SparkData = { s: number[]; b: number[] };

export function sparkOf(t: BacktestRow | null): SparkData | null {
  if (!t?.curve || t.curve.length < 2) return null;
  const step = Math.max(1, Math.floor(t.curve.length / 40));
  const kept = t.curve.filter((_, i) => i % step === 0 || i === t.curve!.length - 1);
  return { s: kept.map((p) => p.strategy), b: kept.map((p) => p.spy) };
}

// One row of the strategies list. Every number is copied from the stored test row.
export type ListRow = {
  id: string;
  name: string;
  versions: number;
  version: number;
  changed: string;
  status: Status;
  ret: number | null; // return on the dates the rules were built on
  held: number | null; // return on the held-out dates
  vsSpy: number | null; // percentage points, as the backtester wrote them
  spark: SparkData | null;
};

export function toListRow({ strategy, versions, changed, latest }: StrategySummary): ListRow {
  const t = latest.backtest;
  const done = t?.status === "done" ? t : null;
  return {
    id: strategy.id,
    name: strategy.name,
    versions,
    version: latest.version,
    changed,
    status: statusOf(t),
    ret: done?.in_sample?.total_return ?? null,
    held: done?.held_out?.total_return ?? null,
    vsSpy: done?.in_sample?.vs_spy_points ?? null,
    spark: sparkOf(done),
  };
}

// Lines in `next` that `prev` does not have, and the other way round. For "what changed" and "rules that differ".
export function lineDiff(prev: string, next: string) {
  const lines = (s: string) => s.split("\n").map((l) => l.trim()).filter(Boolean);
  const a = lines(prev);
  const b = lines(next);
  return { added: b.filter((l) => !a.includes(l)), removed: a.filter((l) => !b.includes(l)) };
}
