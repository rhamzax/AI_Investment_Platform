// Rows and wording for the improving agent (docs/design/M1-28.md). Every number shown was written by the backend: nothing is worked out here.

export type ImproveRunRow = {
  id: string;
  strategy_id: string;
  base_version_id: string;
  keep_id: string | null;
  status: "running" | "done" | "failed" | "stopped";
  stop_reason: "rounds" | "no_gain" | "time" | "cost" | "day_limit" | "user" | "error" | null;
  error: string | null;
  end_date: string;
  b_start: string;
  c_start: string;
  max_rounds: number;
  cost_cents: number;
  best_round: number | null;
  // Scored once at the end. The shape inside is the backend's: read it only through `heldOutNumber`.
  held_out: Record<string, unknown> | null;
  held_out_uses: number | null;
  tried_total: number | null;
  decision: "accepted" | "rejected" | null;
  new_version_id: string | null;
  created_at: string;
};

export type ImproveRoundRow = {
  id: string;
  run_id: string;
  n: number;
  status: "kept" | "rejected";
  reason_code: string;
  change_text: string | null;
  agent_reason: string | null;
  before: unknown;
  after: unknown;
  spy: unknown;
};

const isRecord = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);

// The four stretch scores (return % minus biggest fall %, in points) out of a saved `before`, `after` or `spy` blob.
// ASSUMED shape: an array, or an object holding the array under `scores` or `strategy`. Anything else gives no numbers.
export function stretchScores(blob: unknown): (number | null)[] {
  const list = Array.isArray(blob) ? blob : isRecord(blob) ? (blob.scores ?? blob.strategy ?? blob.stretches) : null;
  const out = Array.isArray(list) ? list.map((x) => (x == null || Number.isNaN(Number(x)) ? null : Number(x))) : [];
  return [0, 1, 2, 3].map((i) => out[i] ?? null);
}

// One of the three held-out blocks (`original`, `winner`, `spy`): its return as a fraction. ASSUMED key `total_return`.
export function heldOutReturn(held: ImproveRunRow["held_out"], who: "original" | "winner" | "spy"): number | null {
  const block = held?.[who];
  const v = isRecord(block) ? (block.total_return ?? block.return) : block;
  return typeof v === "number" ? v : null;
}

export function reasonText(code: string, tried: number | null): string {
  switch (code) {
    case "kept":
      return "Better in 3 of the 4 stretches (all 4 if it added a rule), and its worst stretch was no worse.";
    case "could_be_luck":
      return `Better, but not by more than luck could explain after ${tried ?? "several"} tries.`;
    case "too_few_stretches":
      return "Not better often enough across the four stretches.";
    case "worse_worst":
      return "Its worst stretch was worse than before.";
    case "fragile":
      return "A 10% nudge to one of its numbers lost the gain.";
    case "not_one_change":
      return "The agent changed more than one rule at once.";
    case "stocks_changed":
      return "The agent tried to change the stocks, which is not allowed.";
    case "never_trades":
      return "It never bought anything in these dates.";
    case "invalid":
      return "The rules it wrote can’t be tested.";
    case "asked_question":
      return "The agent asked a question instead of proposing a change.";
    case "model_error":
      return "The agent had an error this round.";
    default:
      return "Not kept.";
  }
}

export function stopText(reason: ImproveRunRow["stop_reason"], rounds: number): string {
  switch (reason) {
    case "rounds":
      return `It used all ${rounds} rounds.`;
    case "no_gain":
      return "Three rounds in a row kept nothing, so it stopped.";
    case "time":
      return "It reached the 30-minute limit.";
    case "cost":
      return "It reached the 50 cent limit on AI use for one run.";
    case "day_limit":
      return "Today’s spending limit was reached. Keep improving carries on tomorrow.";
    case "user":
      return "You stopped it.";
    case "error":
      return "A problem with prices or the app stopped it.";
    default:
      return "";
  }
}
