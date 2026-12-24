import type { BacktestRow, StrategySummary } from "@/lib/m1Types";
import { sentences } from "@/lib/rulesText";

export type Status = "tested" | "running" | "failed" | "draft";

export const STATUS_LABEL: Record<Status, string> = {
  tested: "Tested",
  running: "Test running",
  failed: "Test failed",
  draft: "Draft",
};

export const statusOf = (t: BacktestRow | null): Status => (!t ? "draft" : t.status === "done" ? "tested" : t.status);

// A test that never bought: no trades saved, none closed, and no "still open" warning. Its 0.0% says nothing about the idea.
export const neverBought = (t: BacktestRow | null): boolean =>
  t?.status === "done" &&
  (t.trades ?? []).length === 0 &&
  (t.in_sample?.trades ?? 0) === 0 &&
  !(t.warnings ?? []).some((w) => /still open/i.test(w));

// The backtester's own "never triggered" warning and the old "Fewer than 30 trades" one are replaced by the note.
export const shownWarnings = (t: BacktestRow): string[] =>
  (t.warnings ?? []).filter((w) => !(neverBought(t) && /^(These rules never triggered|Fewer than 30)/i.test(w)));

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
  spy: number | null; // SPY on the built-on dates
  heldSpy: number | null; // SPY on the held-out dates
  vsSpy: number | null; // percentage points on the built-on dates, as the backtester wrote them
  spark: SparkData | null;
  noTrades: boolean;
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
    spy: done?.in_sample?.spy_return ?? null,
    heldSpy: done?.held_out?.spy_return ?? null,
    vsSpy: done?.in_sample?.vs_spy_points ?? null,
    spark: sparkOf(done),
    noTrades: neverBought(t),
  };
}

const NUM = /\d+(?:\.\d+)?%?/g;
const shape = (line: string) => line.replace(NUM, "#");

// "What changed": a line that only differs in its numbers is one "Changed" item with "(was 30)". Other lines are Added or Removed.
export function changeList(prev: string, next: string) {
  const { added, removed } = lineDiff(prev, next);
  const left = [...removed];
  const out: { tag: "Changed" | "Added" | "Removed"; text: string }[] = [];
  for (const line of added) {
    const i = left.findIndex((r) => shape(r) === shape(line));
    if (i < 0) {
      out.push({ tag: "Added", text: line });
      continue;
    }
    const [old] = left.splice(i, 1);
    const now = line.match(NUM) ?? [];
    const was = (old.match(NUM) ?? []).filter((n, k) => n !== now[k]).join(", ");
    out.push({ tag: "Changed", text: `${line.replace(/\.$/, "")}${was ? ` (was ${was})` : ""}` });
  }
  for (const r of left) out.push({ tag: "Removed", text: r });
  return out;
}

// Lines in `next` that `prev` does not have, and the other way round. For "what changed" and "rules that differ".
export function lineDiff(prev: string, next: string) {
  const a = sentences(prev);
  const b = sentences(next);
  return { added: b.filter((l) => !a.includes(l)), removed: a.filter((l) => !b.includes(l)) };
}
