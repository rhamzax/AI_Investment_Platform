"use client";

import { Check, RefreshCw, Repeat, Square, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { APP_PRIMARY, APP_SECONDARY } from "@/components/AuthCard";
import { detailText, NETWORK_ERROR, postJson } from "@/lib/m1Api";

// One place for the send / disable / error pattern. `go` returns the path to open, or nothing to just refresh.
function useSend() {
  const router = useRouter();
  const [sending, setSending] = useState<string | null>(null);
  const [error, setError] = useState("");
  async function send(key: string, path: string, body: unknown, after: (status: number, data: Record<string, unknown>) => string | null | undefined) {
    setError("");
    setSending(key);
    try {
      const { status, data } = await postJson(path, body);
      const next = after(status, data);
      if (next === undefined) {
        setError(detailText(data, "That didn’t work. Try again."));
      } else if (next) {
        router.push(next); // leave `sending` on while the next page opens, so a double click can't send twice
        return;
      } else {
        router.refresh();
      }
    } catch {
      setError(NETWORK_ERROR);
    }
    setSending(null);
  }
  return { sending, error, send };
}

const Error_ = ({ text }: { text: string }) => (
  <p role="alert" className="font-semibold text-critical empty:hidden">
    {text}
  </p>
);

// "Run once" and "Keep improving". 202 opens the new run; 409 with a run id opens the run already going.
export function ImproveStart({ strategyId, version, keepOn }: { strategyId: string; version: number; keepOn: boolean }) {
  const { sending, error, send } = useSend();
  const open = (s: number, d: Record<string, unknown>) =>
    (s === 202 || s === 409 || s === 201) && typeof d.improve_run_id === "string" ? `/strategies/${strategyId}/improve/${d.improve_run_id}` : undefined;
  return (
    <div className="grid gap-3">
      <div className="grid gap-3 min-[600px]:grid-cols-2">
        <button
          type="button"
          disabled={sending !== null}
          className={APP_PRIMARY}
          onClick={() => send("once", `/strategies/${strategyId}/improve`, { version, max_rounds: 6 }, open)}
        >
          <RefreshCw size={20} strokeWidth={2} aria-hidden="true" />
          {sending === "once" ? "Starting…" : "Run once"}
        </button>
        <button
          type="button"
          disabled={sending !== null || keepOn}
          className={APP_SECONDARY}
          onClick={() => send("keep", `/strategies/${strategyId}/improve/keep`, { version }, (s, d) => open(s, d) ?? (s === 201 || s === 202 ? null : undefined))}
        >
          <Repeat size={20} strokeWidth={2} aria-hidden="true" />
          {sending === "keep" ? "Starting…" : keepOn ? "Keep improving is on" : "Keep improving"}
        </button>
      </div>
      <Error_ text={error} />
    </div>
  );
}

// Stop. For a "Keep improving" run it switches the whole thing off; otherwise it stops this run.
export function StopButton({ runId, keepId }: { runId: string; keepId?: string | null }) {
  const { sending, error, send } = useSend();
  return (
    <div className="grid gap-2">
      <button
        type="button"
        disabled={sending !== null}
        className={APP_SECONDARY}
        onClick={() => send("stop", keepId ? `/improve/keep/${keepId}/stop` : `/improve/${runId}/stop`, {}, (s) => (s === 202 || s === 200 ? null : undefined))}
      >
        <Square size={20} strokeWidth={2} aria-hidden="true" />
        {sending ? "Stopping…" : keepId ? "Stop keep improving" : "Stop"}
      </button>
      <Error_ text={error} />
    </div>
  );
}

// Stops "Keep improving" when no run is going right now (it is waiting for tomorrow).
export function StopKeepButton({ keepId }: { keepId: string }) {
  return <StopButton runId="" keepId={keepId} />;
}

// Scores the last dates for a finished "Keep improving" run. Slow, and every scoring makes the dates weaker evidence, so it says so first.
export function ScoreButton({ runId }: { runId: string }) {
  const { sending, error, send } = useSend();
  return (
    <div className="grid max-w-xl gap-3">
      <p className="text-ink-secondary">
        Your original test already showed these last dates, so this is not new evidence. Each time they are scored, a good result means less.
      </p>
      <button type="button" disabled={sending !== null} aria-busy={sending !== null} className={APP_PRIMARY} onClick={() => send("score", `/improve/${runId}/held-out`, {}, (s) => (s === 200 ? null : undefined))}>
        <Check size={20} strokeWidth={2} aria-hidden="true" />
        {sending ? "Scoring… this can take a minute" : "Score the last dates"}
      </button>
      <p role="status" className="text-ink-secondary empty:hidden">{sending ? "Testing both versions on the last dates. Keep this page open." : ""}</p>
      <Error_ text={error} />
    </div>
  );
}

export function DecisionButtons({ runId }: { runId: string }) {
  const { sending, error, send } = useSend();
  const decide = (accept: boolean) => send(accept ? "yes" : "no", `/improve/${runId}/decision`, { accept }, (s) => (s === 200 || s === 201 ? null : undefined));
  return (
    <div className="grid gap-3">
      <div className="grid gap-3 min-[600px]:grid-cols-2">
        <button type="button" disabled={sending !== null} className={APP_PRIMARY} onClick={() => decide(true)}>
          <Check size={20} strokeWidth={2} aria-hidden="true" />
          {sending === "yes" ? "Saving…" : "Save as new version"}
        </button>
        <button type="button" disabled={sending !== null} className={APP_SECONDARY} onClick={() => decide(false)}>
          <X size={20} strokeWidth={2} aria-hidden="true" />
          {sending === "no" ? "Discarding…" : "Discard"}
        </button>
      </div>
      <Error_ text={error} />
    </div>
  );
}
