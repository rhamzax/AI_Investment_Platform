"use client";

import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";

import { APP_PRIMARY } from "@/components/AuthCard";
import { FIELD } from "@/components/IdeaForm";
import { detailText, NETWORK_ERROR, postJson } from "@/lib/m1Api";
import {
  buildCards,
  inputKey,
  inputText,
  isInput,
  problemWith,
  rowText,
  unitOf,
  type Input,
  type Row,
} from "@/lib/ruleSentences";
import { sentences } from "@/lib/rulesText";

// JSON pointer, as POST /strategies/{id}/versions expects.
const pointer = (path: string[]) => "/" + path.map((p) => p.replace(/~/g, "~0").replace(/\//g, "~1")).join("/");

const RING = "focus-visible:border-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent";

// Every number sits inside the sentence it belongs to. The route saves one number per request, so once one box
// changes the others are locked (shortcut: send several together once the backend takes a list).
export function ChangeNumber({
  strategyId,
  baseVersion,
  spec,
  rulesText,
}: {
  strategyId: string;
  baseVersion: number;
  spec: Record<string, unknown>;
  rulesText: string;
}) {
  const router = useRouter();
  const cards = useMemo(() => buildCards(spec, sentences(rulesText)), [spec, rulesText]);
  const inputs = cards.flatMap((c) => c.rows.flat()).filter(isInput);
  const [text, setText] = useState<Record<string, string>>(() => Object.fromEntries(inputs.map((i) => [inputKey(i), String(i.shown)])));
  const [error, setError] = useState<{ key: string; message: string } | null>(null);
  const [sending, setSending] = useState(false);

  const changed = inputs.find((i) => text[inputKey(i)] !== String(i.shown));
  const value = (i: Input) => (text[inputKey(i)].trim() === "" ? NaN : Number(text[inputKey(i)]));
  const problem = changed ? problemWith(changed, value(changed)) : "";

  if (inputs.length === 0) return <p className="text-ink-secondary">These rules have no numbers to change here.</p>;

  function change(i: Input, v: string) {
    setError(null);
    setText({ ...text, [inputKey(i)]: v });
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (sending || !changed || problem) return;
    const key = inputKey(changed);
    setError(null);
    setSending(true);
    try {
      const { status, data } = await postJson(`/strategies/${encodeURIComponent(strategyId)}/versions`, {
        base_version: baseVersion,
        path: pointer(changed.path),
        value: changed.toRaw(value(changed)),
      });
      if (status === 201 && typeof data.version === "number") {
        router.push(`/strategies/${strategyId}/v/${data.version}`);
        return; // stays disabled until the page changes
      }
      setError({ key, message: detailText(data, "We couldn't save that change.") });
      if (status === 409) router.refresh(); // the rules changed elsewhere: show the latest
    } catch {
      setError({ key, message: NETWORK_ERROR });
    }
    setSending(false);
  }

  // A function, not a component: a component defined here would remount on every key press and drop focus.
  function renderRow(row: Row, id: string) {
    return (
      <li key={id} className="border-t border-line py-4 first:border-t-0 first:pt-0 last:pb-0">
        <p className="text-base leading-7">
          {row.map((p, n) => {
            if (!isInput(p)) return <span key={n}>{p}</span>;
            const key = inputKey(p);
            const n1 = value(p);
            const bad = key === (changed && inputKey(changed)) && !!problem;
            const unit = unitOf(p, n1);
            const fieldId = `${id}-${n}`;
            return (
              <span key={n} className="inline-flex items-center gap-1.5 align-middle">
                {p.prefix ? <span aria-hidden="true">{p.prefix}</span> : null}
                <label htmlFor={fieldId} className="sr-only">
                  {rowText(row, (i) => (i === p ? "blank" : inputText(i, i.shown)))}
                </label>
                <input
                  id={fieldId}
                  type="text"
                  inputMode={p.int ? "numeric" : "decimal"}
                  autoComplete="off"
                  value={text[key]}
                  disabled={sending || (!!changed && changed !== p)}
                  onChange={(e) => change(p, e.target.value)}
                  aria-invalid={bad || error?.key === key}
                  aria-describedby={`${id}-msg`}
                  className={`${FIELD} ${RING} min-h-11 w-auto! text-end tabular-nums`}
                  size={p.int ? 4 : 7}
                />
                {unit ? <span className={unit.startsWith("-") ? "-ms-1" : ""}>{unit}</span> : null}
              </span>
            );
          })}
        </p>
        <div id={`${id}-msg`} className="empty:hidden">
          {row.filter(isInput).map((p) => {
            const key = inputKey(p);
            if (!changed || changed !== p) return null;
            return (
              <div key={key} className="mt-1 grid gap-1 text-sm">
                <p className="flex flex-wrap items-center gap-x-3 text-ink-secondary">
                  <span>was {inputText(p, p.shown)}</span>
                  <button
                    type="button"
                    disabled={sending}
                    onClick={() => change(p, String(p.shown))}
                    className="inline-flex min-h-11 items-center font-semibold text-ink underline underline-offset-4 disabled:opacity-50"
                  >
                    Undo
                  </button>
                </p>
                {problem ? <p className="text-xs text-critical">{problem}</p> : null}
                {error?.key === key ? (
                  <p role="alert" className="font-semibold text-critical">
                    {error.message}
                  </p>
                ) : null}
              </div>
            );
          })}
        </div>
      </li>
    );
  }

  return (
    <form onSubmit={submit} noValidate className="grid gap-4">
      {cards.map((c) => (
        <section key={c.id} aria-labelledby={`card-${c.id}`} className="rounded-2xl border border-line bg-card p-5">
          <h2 id={`card-${c.id}`} className="font-semibold">
            {c.title}
          </h2>
          {c.joiner ? <p className="mt-1 text-ink-secondary">{c.joiner}</p> : null}
          <ul className="mt-3">
            {c.rows.map((row, r) => renderRow(row, `${c.id}-${r}`))}
          </ul>
        </section>
      ))}
      <div className="sticky bottom-[calc(88px+env(safe-area-inset-bottom))] z-[5] flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-line bg-card px-4 py-3 min-[900px]:bottom-4">
        <p role="status" className="text-ink-secondary">
          {changed ? "Save this change first, then edit the next one." : ""}
        </p>
        <button type="submit" disabled={sending || !changed || !!problem} className={APP_PRIMARY}>
          {sending ? "Saving…" : `Save as version ${baseVersion + 1}`}
        </button>
      </div>
    </form>
  );
}
