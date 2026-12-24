"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";

import { APP_PRIMARY } from "@/components/AuthCard";
import { detailText, NETWORK_ERROR, postJson } from "@/lib/m1Api";

export const FIELD =
  "w-full rounded-lg border border-line bg-page px-3 py-2 text-base text-ink placeholder:text-ink-secondary disabled:opacity-60 min-[900px]:text-sm";

const EXAMPLES = [
  "Buy when the price crosses its 200-day average",
  "Buy SPY when RSI drops below 30, sell when it rises above 55",
  "Buy Apple and Microsoft above their 50-day average, with a 10% stop loss",
];

export type Blocked = "limit" | "paused" | null;

export function BlockedBanner({ blocked }: { blocked: Blocked }) {
  if (!blocked) return null;
  return (
    <div role="status" className="grid gap-1 rounded-2xl bg-warning px-4 py-3 text-warning-ink">
      {blocked === "limit" ? (
        <>
          <p className="font-semibold">You&rsquo;ve used today&rsquo;s ideas</p>
          <p>More after midnight UTC, when the count resets. Until then you can still run backtests and edit rules by number.</p>
        </>
      ) : (
        <>
          <p className="font-semibold">New ideas are paused until tomorrow</p>
          <p>
            The app has reached its daily budget for the AI, across all users. Backtests and editing keep working. This
            doesn&rsquo;t use any of your own ideas.
          </p>
        </>
      )}
      <Link href="/strategies" className="inline-flex min-h-11 items-center font-semibold underline underline-offset-4">
        Go to my strategies
      </Link>
    </div>
  );
}

// `off`: the tables are not in the database yet, so an idea could not be saved. The button says so instead of failing.
export function IdeaForm({ off = false }: { off?: boolean }) {
  const router = useRouter();
  const ref = useRef<HTMLTextAreaElement>(null);
  const [idea, setIdea] = useState("");
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);
  const [blocked, setBlocked] = useState<Blocked>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const text = idea.trim();
    if (!text) {
      setError("Describe an idea first, or pick one of the examples.");
      ref.current?.focus();
      return;
    }
    setError("");
    setSending(true);
    try {
      const { status, data } = await postJson("/strategist/runs", { idea: text });
      if (status === 202 || (status === 409 && typeof data.run_id === "string")) {
        router.replace(`/new?run=${encodeURIComponent(String(data.run_id))}`);
        return; // stays disabled until the page changes
      }
      if (status === 429) setBlocked("limit");
      else if (status === 503) setBlocked("paused");
      else setError(detailText(data, "We couldn't start that. Try again."));
    } catch {
      setError(NETWORK_ERROR);
    }
    setSending(false);
  }

  return (
    <form onSubmit={submit} noValidate className="grid gap-6">
      <BlockedBanner blocked={blocked} />
      <div className="rounded-2xl border border-line bg-card has-[textarea:focus-visible]:border-accent">
        <label htmlFor="idea" className="block px-5 pt-4 font-semibold">
          Your idea
        </label>
        <textarea
          id="idea"
          ref={ref}
          value={idea}
          onChange={(e) => setIdea(e.target.value)}
          maxLength={1000}
          rows={4}
          disabled={!!blocked}
          aria-invalid={!!error}
          aria-describedby="idea-help idea-error"
          placeholder={blocked ? "Ideas are back after midnight UTC" : "Buy big companies after a sharp drop, sell when they recover"}
          className="block w-full resize-none bg-transparent px-5 py-3 text-base text-ink outline-none placeholder:text-ink-secondary disabled:opacity-60"
        />
        <div className="flex items-center justify-between gap-4 border-t border-line px-5 py-3">
          <p id="idea-help" className="text-xs tabular-nums text-ink-secondary">
            {idea.length.toLocaleString("en-US")} / 1,000
          </p>
          <button type="submit" disabled={off || sending || !!blocked} className={APP_PRIMARY}>
            {sending ? "Sending…" : "Test this idea"}
          </button>
        </div>
      </div>
      <p id="idea-error" role="alert" className="text-critical empty:hidden">
        {error}
      </p>
      {!blocked ? (
        <section aria-labelledby="examples" className="overflow-hidden rounded-2xl border border-line bg-card">
          <h2 id="examples" className="px-5 py-3 font-semibold">
            Start from an example
          </h2>
          {EXAMPLES.map((text) => (
            <button
              key={text}
              type="button"
              onClick={() => {
                setIdea(text);
                setError("");
                ref.current?.focus();
              }}
              className="flex min-h-11 w-full items-center border-t border-line px-5 py-3 text-start text-ink-secondary transition-colors hover:bg-card-hover hover:text-ink"
            >
              {text}
            </button>
          ))}
        </section>
      ) : null}
    </form>
  );
}
