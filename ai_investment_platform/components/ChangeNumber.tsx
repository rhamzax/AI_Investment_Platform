"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { PRIMARY_BTN } from "@/components/AuthCard";
import { FIELD } from "@/components/IdeaForm";
import { detailText, NETWORK_ERROR, postJson } from "@/lib/m1Api";

type Leaf = { path: string[]; value: number };

function leaves(node: unknown, path: string[] = [], out: Leaf[] = []): Leaf[] {
  if (typeof node === "number") out.push({ path, value: node });
  else if (Array.isArray(node)) node.forEach((x, i) => leaves(x, [...path, String(i)], out));
  else if (node && typeof node === "object")
    for (const [k, v] of Object.entries(node)) leaves(v, [...path, k], out);
  return out;
}

// JSON pointer, as POST /strategies/{id}/versions expects.
const pointer = (path: string[]) => "/" + path.map((p) => p.replace(/~/g, "~0").replace(/\//g, "~1")).join("/");

const get = (node: unknown, path: string[]): unknown =>
  path.reduce<unknown>((n, k) => (n && typeof n === "object" ? (n as Record<string, unknown>)[k] : undefined), node);

const NAMES: Record<string, string> = { rsi14: "RSI(14)", close: "The price" };
const OPS: Record<string, string> = { "<": "is below", ">": "is above", "<=": "is at most", ">=": "is at least" };
const SIZING: Record<string, string> = { pct_per_stock: "% of account per stock", max_positions: "Most stocks held at once" };
const SECTIONS: Record<string, string> = { entry: "Buy when", exit: "Sell when", sizing: "How much" };

// Plain words for one number. The spec shape is assumed (see m1Types.ts); anything unknown falls back to its path.
function labelOf(spec: unknown, path: string[]): string {
  const key = path[path.length - 2];
  if (path[0] === "sizing" && SIZING[path[1]]) return SIZING[path[1]];
  if (key === "held_days") return "Held for this many days";
  if (key === "stop_pct") return "Down from the buy price, %";
  if (key === "right") {
    const cond = get(spec, path.slice(0, -2)) as { left?: string; op?: string } | undefined;
    if (cond?.left && cond.op) return `${NAMES[cond.left] ?? cond.left} ${OPS[cond.op] ?? cond.op}`;
  }
  return path.slice(1).join(" › ");
}

// Every changeable number on one screen, one button. The route changes one number per request, so a save with
// several changes is refused for now (shortcut: send them together once the backend takes a list).
export function ChangeNumber({
  strategyId,
  baseVersion,
  spec,
  sample,
}: {
  strategyId: string;
  baseVersion: number;
  spec: Record<string, unknown>;
  sample: boolean;
}) {
  const router = useRouter();
  const options = leaves(spec);
  const [text, setText] = useState(() => options.map((o) => String(o.value)));
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [sending, setSending] = useState(false);

  if (options.length === 0) return <p className="text-ink-secondary">These rules have no numbers to change.</p>;

  const sections = [...new Set(options.map((o) => o.path[0]))];

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (sending) return;
    setNote("");
    const values = text.map((t) => (t.trim() === "" ? NaN : Number(t)));
    if (values.some((v) => !Number.isFinite(v))) return setError("Every box needs a number.");
    const changed = options.map((o, i) => ({ o, v: values[i] })).filter(({ o, v }) => v !== o.value);
    if (changed.length === 0) return setError("Change at least one number first.");
    if (sample) {
      setError("");
      return setNote("Sample data: nothing was saved.");
    }
    if (changed.length > 1) return setError("For now, save one changed number at a time. Change one, save, then change the next.");
    setError("");
    setSending(true);
    try {
      const { status, data } = await postJson(`/strategies/${encodeURIComponent(strategyId)}/versions`, {
        base_version: baseVersion,
        path: pointer(changed[0].o.path),
        value: changed[0].v,
      });
      if (status === 201 && typeof data.version === "number") {
        router.push(`/strategies/${strategyId}/v/${data.version}`);
        return;
      }
      setError(detailText(data, "We couldn't save that change."));
      if (status === 409) router.refresh(); // the rules changed elsewhere: show the latest
    } catch {
      setError(NETWORK_ERROR);
    }
    setSending(false);
  }

  return (
    <form onSubmit={submit} noValidate className="grid gap-6">
      {sections.map((s) => (
        <fieldset key={s} className="grid gap-1">
          <legend className="mb-1 text-sm font-semibold uppercase tracking-wide text-ink-secondary">{SECTIONS[s] ?? "Other"}</legend>
          {options.map((o, i) =>
            o.path[0] !== s ? null : (
              <label key={i} className="flex min-h-12 items-center justify-between gap-4 py-1">
                <span>{labelOf(spec, o.path)}</span>
                <input
                  type="number"
                  step="any"
                  inputMode="decimal"
                  value={text[i]}
                  onChange={(e) => setText(text.map((t, j) => (j === i ? e.target.value : t)))}
                  aria-invalid={!!error}
                  aria-describedby="edit-msg"
                  className={`${FIELD} min-h-12 w-28 text-end tabular-nums`}
                />
              </label>
            ),
          )}
        </fieldset>
      ))}
      <p id="edit-msg" role="alert" className="font-semibold text-critical empty:hidden">
        {error}
      </p>
      <p role="status" className="text-ink-secondary empty:hidden">
        {note}
      </p>
      <button type="submit" disabled={sending} className={`${PRIMARY_BTN} sm:max-w-xs`}>
        {sending ? "Saving…" : `Save as version ${baseVersion + 1}`}
      </button>
    </form>
  );
}
