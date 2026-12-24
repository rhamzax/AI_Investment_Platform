"use client";

import { FlaskConical } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";

import { PRIMARY_BTN } from "@/components/AuthCard";
import { detailText, NETWORK_ERROR, postJson } from "@/lib/m1Api";

export const FIELD =
  "w-full rounded-2xl border border-field-edge bg-card px-4 py-3 text-base text-ink placeholder:text-ink-secondary disabled:opacity-60";

const EXAMPLES = [
  "Buy when the price crosses its 200-day average",
  "Hold the five strongest stocks each month",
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

export function IdeaForm({ blocked: initialBlocked, sample }: { blocked: Blocked; sample: boolean }) {
  const router = useRouter();
  const ref = useRef<HTMLTextAreaElement>(null);
  const [idea, setIdea] = useState("");
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);
  const [blocked, setBlocked] = useState<Blocked>(initialBlocked);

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
    if (sample) {
      router.push("/new?run=sample-working");
      return;
    }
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
    <form onSubmit={submit} noValidate className="grid gap-4">
      <BlockedBanner blocked={blocked} />
      <label htmlFor="idea" className="font-semibold">
        Describe a trading idea
      </label>
      <textarea
        id="idea"
        ref={ref}
        value={idea}
        onChange={(e) => setIdea(e.target.value)}
        maxLength={1000}
        rows={5}
        disabled={!!blocked}
        aria-invalid={!!error}
        aria-describedby="idea-help idea-error"
        placeholder={blocked ? "Ideas are back after midnight UTC" : "Buy big companies after a sharp drop, sell when they recover"}
        className={FIELD}
      />
      <p id="idea-help" className="text-sm text-ink-secondary">
        {idea.length.toLocaleString("en-US")} / 1,000 characters
      </p>
      <p id="idea-error" role="alert" className="font-semibold text-critical empty:hidden">
        {error}
      </p>
      <button type="submit" disabled={sending || !!blocked} className={`${PRIMARY_BTN} sm:max-w-xs`}>
        <FlaskConical size={20} strokeWidth={2} aria-hidden="true" />
        {sending ? "Sending…" : "Test this idea"}
      </button>
      {!blocked ? (
        <div>
          <p className="text-sm text-ink-secondary">Or start from one of these:</p>
          {EXAMPLES.map((text) => (
            <button
              key={text}
              type="button"
              onClick={() => {
                setIdea(text);
                setError("");
                ref.current?.focus();
              }}
              className="block min-h-11 py-2 text-start underline underline-offset-4"
            >
              {text}
            </button>
          ))}
        </div>
      ) : null}
    </form>
  );
}
