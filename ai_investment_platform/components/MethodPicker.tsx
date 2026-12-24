"use client";

import { useRef, useState } from "react";

import { APP_PRIMARY } from "@/components/AuthCard";
import { BlockedBanner, FIELD, IdeaForm, useSendIdea } from "@/components/IdeaForm";

const TICKER = /^[A-Z0-9.-]{1,10}$/;
// The base amount is half of the amount named, and the spec allows a base of $500 to $50,000.
const MIN = 1000;
const MAX = 100000;
const METHODS = [
  { id: "idea", label: "Your own idea" },
  { id: "core", label: "Core Position" },
] as const;

// Posts one sentence to the Strategist route. The server recognises the method's name before any model is used,
// so only a validated ticker and a number leave this form.
function CoreForm() {
  const tickerRef = useRef<HTMLInputElement>(null);
  const amountRef = useRef<HTMLInputElement>(null);
  const [ticker, setTicker] = useState("");
  const [amount, setAmount] = useState("");
  const [problem, setProblem] = useState<{ field: "ticker" | "amount"; message: string } | null>(null);
  const { send, error, sending, blocked } = useSendIdea();

  function submit(e: React.FormEvent) {
    e.preventDefault();
    if (sending) return;
    const t = ticker.trim().toUpperCase();
    const n = Number(amount.replace(/[$,\s]/g, ""));
    if (!TICKER.test(t)) {
      setProblem({ field: "ticker", message: "Enter one stock or fund symbol, for example SOXL." });
      tickerRef.current?.focus();
      return;
    }
    if (!Number.isFinite(n) || n < MIN || n > MAX) {
      setProblem({ field: "amount", message: `Enter an amount from $${MIN.toLocaleString("en-US")} to $${MAX.toLocaleString("en-US")}.` });
      amountRef.current?.focus();
      return;
    }
    setProblem(null);
    return send(`Run Core Position Trading on ${t} with $${n.toLocaleString("en-US", { maximumFractionDigits: 2 })}`);
  }

  return (
    <form onSubmit={submit} noValidate className="grid gap-6">
      <BlockedBanner blocked={blocked} />
      <div className="grid gap-4 rounded-2xl border border-line bg-card p-5">
        <div className="grid gap-2">
          <h2 className="font-semibold">Core Position Trading</h2>
          <p className="text-ink-secondary">
            Keeps a base amount in one stock or fund, plus a cash reserve. Each morning it places a buy order below and a sell order above its
            balance price, using prices up to the day before. It can trail simply holding the fund, so the result shows both.
          </p>
        </div>
        <div className="grid gap-4 min-[600px]:grid-cols-2">
          <div className="grid gap-1">
            <label htmlFor="core-ticker" className="font-semibold">
              Stock or fund
            </label>
            <input
              id="core-ticker"
              ref={tickerRef}
              value={ticker}
              onChange={(e) => setTicker(e.target.value.toUpperCase())}
              maxLength={10}
              autoCapitalize="characters"
              autoComplete="off"
              spellCheck={false}
              placeholder="SOXL"
              disabled={!!blocked}
              aria-invalid={problem?.field === "ticker"}
              aria-describedby="core-error"
              className={`${FIELD} min-h-11`}
            />
          </div>
          <div className="grid gap-1">
            <label htmlFor="core-amount" className="font-semibold">
              Amount in dollars
            </label>
            <input
              id="core-amount"
              ref={amountRef}
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              inputMode="decimal"
              autoComplete="off"
              placeholder="20,000"
              disabled={!!blocked}
              aria-invalid={problem?.field === "amount"}
              aria-describedby="core-amount-help core-error"
              className={`${FIELD} min-h-11 tabular-nums`}
            />
            <p id="core-amount-help" className="text-sm text-ink-secondary">
              Half is held in the fund and half starts as cash reserve.
            </p>
          </div>
        </div>
        <button type="submit" disabled={sending || !!blocked} className={`${APP_PRIMARY} justify-self-start`}>
          {sending ? "Sending…" : "Test Core Position"}
        </button>
      </div>
      <p id="core-error" role="alert" className="text-critical empty:hidden">
        {problem?.message ?? error}
      </p>
    </form>
  );
}

// Testing an idea comes first. Core Position is a ready-made method with its own form.
export function MethodPicker({ initialIdea }: { initialIdea: string }) {
  const [method, setMethod] = useState<(typeof METHODS)[number]["id"]>("idea");
  return (
    <div className="grid gap-6">
      <div role="group" aria-label="What to test" className="grid grid-cols-2 gap-1 rounded-full bg-neutral-surface p-1">
        {METHODS.map((m) => (
          <button
            key={m.id}
            type="button"
            aria-pressed={method === m.id}
            onClick={() => setMethod(m.id)}
            className="min-h-11 rounded-full text-sm font-semibold text-ink-secondary aria-pressed:bg-action aria-pressed:text-action-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            {m.label}
          </button>
        ))}
      </div>
      {method === "idea" ? <IdeaForm initialIdea={initialIdea} /> : <CoreForm />}
    </div>
  );
}
