"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { SECONDARY_BTN } from "@/components/AuthCard";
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
  const [pick, setPick] = useState(0);
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [sending, setSending] = useState(false);

  if (options.length === 0) return <p className="text-ink-secondary">These rules have no numbers to change.</p>;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setNote("");
    const value = Number(text);
    if (text.trim() === "" || !Number.isFinite(value)) return setError("Type the new number.");
    if (value === options[pick].value) return setError("That is the number it already has. Type a different one.");
    setError("");
    if (sample) return setNote("Sample data: nothing was saved.");
    setSending(true);
    try {
      const { status, data } = await postJson(`/strategies/${encodeURIComponent(strategyId)}/versions`, {
        base_version: baseVersion,
        path: pointer(options[pick].path),
        value,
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
    <form onSubmit={submit} noValidate className="grid gap-4">
      <div className="grid gap-2">
        <label htmlFor="which" className="font-semibold">
          Which number
        </label>
        <select id="which" value={pick} onChange={(e) => setPick(Number(e.target.value))} className={`${FIELD} min-h-12`}>
          {options.map((o, i) => (
            <option key={i} value={i}>
              {o.path.join(" › ")} (now {o.value})
            </option>
          ))}
        </select>
      </div>
      <div className="grid gap-2">
        <label htmlFor="newnum" className="font-semibold">
          New number
        </label>
        <input
          id="newnum"
          type="number"
          step="any"
          inputMode="decimal"
          value={text}
          onChange={(e) => setText(e.target.value)}
          aria-invalid={!!error}
          aria-describedby="newnum-msg"
          className={`${FIELD} min-h-12 sm:max-w-48`}
        />
      </div>
      <p id="newnum-msg" role="alert" className="font-semibold text-critical empty:hidden">
        {error}
      </p>
      <p role="status" className="text-ink-secondary empty:hidden">
        {note}
      </p>
      <button type="submit" disabled={sending} className={`${SECONDARY_BTN} sm:max-w-xs`}>
        {sending ? "Saving…" : `Save as version ${baseVersion + 1}`}
      </button>
      <p className="text-sm text-ink-secondary">
        Saving makes a new version. Version {baseVersion} stays as it is, and the new one needs its own test.
      </p>
    </form>
  );
}
