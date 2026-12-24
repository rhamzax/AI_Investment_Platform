"use client";

import { useEffect, useId, useRef, useState } from "react";

import { APP_PRIMARY, APP_SECONDARY } from "@/components/AuthCard";
import { Disclaimer } from "@/components/Disclaimer";
import { errorMessage } from "@/lib/api";
import type { Order, PaperAccount } from "@/lib/brokerTypes";
import { clock, day, plainNumber, usd2 } from "@/lib/format";
import { detailText, NETWORK_ERROR, postJson } from "@/lib/m1Api";

const FIELD = "mt-1 min-h-11 w-full rounded-lg border border-field-edge bg-page px-3 text-base tabular-nums text-ink";

function uuid(): string {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  const b = crypto.getRandomValues(new Uint8Array(16)); // plain-http pages have no randomUUID
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  const h = Array.from(b, (v) => v.toString(16).padStart(2, "0")).join("");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

// Two or three choices as radio buttons: arrow keys work, and the chosen one is marked by fill, not colour alone.
function Choice<T extends string>({ legend, value, options, onChange }: { legend: string; value: T; options: [T, string][]; onChange: (v: T) => void }) {
  const name = useId();
  return (
    <fieldset>
      <legend className="sr-only">{legend}</legend>
      <div className="grid auto-cols-fr grid-flow-col gap-1 rounded-full bg-neutral-surface p-1">
        {options.map(([v, text]) => (
          <label key={v} className="relative">
            <input type="radio" name={name} value={v} checked={value === v} onChange={() => onChange(v)} className="peer sr-only" />
            <span className="flex min-h-11 cursor-pointer items-center justify-center rounded-full px-3 text-sm font-semibold text-ink-secondary peer-checked:bg-action peer-checked:text-action-ink peer-focus-visible:outline-3 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent">
              {text}
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

// `marketOpen` comes from GET /market/stocks/{ticker}, never the browser's clock. null = not known yet.
export function fillWording(marketOpen: boolean | null): string {
  if (marketOpen == null) return "fills when a price is available";
  return marketOpen ? "fills now at the latest price" : "fills at the next market open";
}

export function placedMessage(o: Order, marketOpen: boolean | null = null): string {
  if (o.status === "filled") return `Filled: ${plainNumber(o.fill_shares)} shares at ${usd2(o.fill_price)}${o.price_time ? ` at ${clock(o.price_time)}` : ""}.`;
  if (o.status === "cancelled") return "Cancelled.";
  if (o.status === "rejected") return `Not placed: ${o.reason ?? "the order was rejected."}`;
  return o.type === "limit"
    ? `Waiting: fills when the price reaches ${usd2(o.limit_price)}. It stays until you cancel it.`
    : marketOpen
      ? "Waiting: fills when the next price arrives."
      : `Waiting: ${fillWording(marketOpen)}.`;
}

type Step = "edit" | "review" | "done";

// What the parent keeps so the form can be rebuilt (a tablet turned) without losing the person's input or the order id.
export type OrderDraft = {
  side: "buy" | "sell";
  type: "market" | "limit";
  unit: "dollars" | "shares";
  amount: string;
  limit: string;
  step: Step;
  placed: Order | null;
  clientId: string | null;
};

export function OrderForm({
  ticker,
  name,
  price,
  priceTime,
  marketOpen,
  account,
  initialSide = "buy",
  draft,
  onDraft,
  onPlaced,
  onClose,
}: {
  ticker: string;
  name: string;
  price: string;
  priceTime: string | null;
  marketOpen: boolean;
  account: PaperAccount;
  initialSide?: "buy" | "sell";
  draft?: OrderDraft | null;
  onDraft?: (d: OrderDraft) => void;
  onPlaced: () => void;
  onClose?: () => void;
}) {
  const id = useId();
  const [side, setSide] = useState<"buy" | "sell">(draft?.side ?? initialSide);
  const [type, setType] = useState<"market" | "limit">(draft?.type ?? "market");
  const [unit, setUnit] = useState<"dollars" | "shares">(draft?.unit ?? "dollars");
  const [amount, setAmount] = useState(draft?.amount ?? "");
  const [limit, setLimit] = useState(draft?.limit ?? "");
  const [step, setStep] = useState<Step>(draft?.step ?? "edit");
  const [sending, setSending] = useState(false);
  const [fieldError, setFieldError] = useState("");
  const [sendError, setSendError] = useState("");
  const [placed, setPlaced] = useState<Order | null>(draft?.placed ?? null);
  // One id per order. A retry after a dropped connection reuses it, so the server places the order once.
  const clientId = useRef<string | null>(draft?.clientId ?? null);

  // `sending` and `sendError` are in the list so the id made by place() is saved even when the send fails.
  useEffect(() => {
    onDraft?.({ side, type, unit, amount, limit, step, placed, clientId: clientId.current });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [side, type, unit, amount, limit, step, placed, sending, sendError]);

  const held = Number(account.holdings.find((h) => h.ticker === ticker)?.shares ?? 0);
  const waitingSells = account.waiting
    .filter((o) => o.ticker === ticker && o.side === "sell" && o.shares)
    .reduce((sum, o) => sum + Number(o.shares), 0);
  const sellable = Math.max(0, held - waitingSells);
  const available = side === "buy" ? usd2(account.available_cash) : `${plainNumber(sellable)} shares`;

  const n = Number(amount);
  const each = type === "limit" ? Number(limit) : Number(price);
  const estimate = !(n > 0) || !(each > 0) ? null : unit === "dollars" ? n : n * each;

  function edit(set: () => void) {
    set();
    setFieldError("");
    setSendError("");
  }

  function review() {
    const maxDecimals = unit === "dollars" ? 2 : 4;
    const ok = new RegExp(`^\\d+(\\.\\d{1,${maxDecimals}})?$`);
    if (!ok.test(amount) || !(n > 0)) {
      setFieldError(unit === "dollars" ? "Enter an amount in dollars, like 250 or 250.50." : "Enter a number of shares, with up to 4 decimals.");
      return;
    }
    if (type === "limit" && !/^\d+(\.\d{1,2})?$/.test(limit)) {
      setFieldError("Enter a limit price, like 182.50.");
      return;
    }
    setStep("review");
  }

  async function place() {
    setSending(true);
    setSendError("");
    clientId.current ??= uuid();
    try {
      const { status, data } = await postJson("/paper/orders", {
        client_id: clientId.current,
        ticker,
        side,
        type,
        ...(unit === "dollars" ? { dollars: amount } : { shares: amount }),
        ...(type === "limit" ? { limit_price: limit } : {}),
      });
      if (status === 200 || status === 201) {
        setPlaced(data as unknown as Order);
        setStep("done");
        onPlaced();
      } else if (status === 422) {
        clientId.current = null; // refused, so nothing was stored: the next try is a new order
        setFieldError(detailText(data, "We couldn't place this order. Check it and try again."));
        setStep("edit");
      } else {
        setSendError(detailText(data, "We couldn't place this order. Try again."));
      }
    } catch (err) {
      setSendError(errorMessage(err, NETWORK_ERROR));
    }
    setSending(false);
  }

  function again() {
    clientId.current = null;
    setPlaced(null);
    setAmount("");
    setLimit("");
    setSending(false);
    setStep("edit");
  }

  const verb = side === "buy" ? "Buy" : "Sell";
  const amountText = unit === "dollars" ? usd2(amount) : `${plainNumber(amount)} shares`;

  if (step === "done" && placed) {
    return (
      <div className="grid gap-4" aria-live="polite">
        <h2 className="text-lg font-semibold">{placed.status === "rejected" ? "Order not placed" : "Order placed"}</h2>
        <p>{placedMessage(placed, marketOpen)}</p>
        <p className="text-ink-secondary">
          {placed.side === "buy" ? "Buy" : "Sell"} {name} ({ticker}), {placed.shares ? `${plainNumber(placed.shares)} shares` : usd2(placed.dollars)},{" "}
          {placed.type} order
          {placed.filled_on ? `, filled ${day(placed.filled_on)}` : ""}.
        </p>
        <div className="flex flex-wrap gap-3">
          <button type="button" onClick={again} className={APP_SECONDARY}>
            New order
          </button>
          {onClose ? (
            <button type="button" onClick={onClose} className={APP_PRIMARY}>
              Done
            </button>
          ) : null}
        </div>
      </div>
    );
  }

  if (step === "review") {
    return (
      <div className="grid gap-4">
        <h2 className="text-lg font-semibold">Review your order</h2>
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2">
          {[
            ["Stock", `${name} (${ticker})`],
            ["Order", `${verb}, ${type}`],
            ["Amount", amountText],
            ...(type === "limit" ? [["Limit price", usd2(limit)]] : []),
            [side === "buy" ? "Estimated cost" : "Estimated proceeds", estimate == null ? "–" : usd2(estimate)],
          ].map(([k, v]) => (
            <div key={k} className="contents">
              <dt className="text-ink-secondary">{k}</dt>
              <dd className="text-right font-medium tabular-nums">{v}</dd>
            </div>
          ))}
        </dl>
        <p className="text-sm text-ink-secondary">
          {type === "market"
            ? `A market order ${fillWording(marketOpen)}, so the price can differ from the estimate.`
            : "A limit order fills only when the price reaches your limit, and stays until you cancel it."}{" "}
          This uses practice money. Nothing real is bought or sold.
        </p>
        {sendError ? (
          <p role="alert" className="text-sm text-critical">
            {sendError}
          </p>
        ) : null}
        <div className="flex flex-wrap gap-3">
          <button type="button" onClick={place} disabled={sending} className={APP_PRIMARY}>
            {sending ? "Placing…" : "Place order"}
          </button>
          <button type="button" onClick={() => setStep("edit")} disabled={sending} className={APP_SECONDARY}>
            Edit
          </button>
        </div>
        <Disclaimer />
      </div>
    );
  }

  const err = fieldError ? `${id}-err` : undefined;
  return (
    <form
      className="grid gap-4"
      noValidate
      onSubmit={(e) => {
        e.preventDefault();
        review();
      }}
    >
      <Choice legend="Buy or sell" value={side} options={[["buy", "Buy"], ["sell", "Sell"]]} onChange={(v) => edit(() => setSide(v))} />
      <Choice legend="Order type" value={type} options={[["market", "Market"], ["limit", "Limit"]]} onChange={(v) => edit(() => setType(v))} />
      <Choice legend="Enter the amount in" value={unit} options={[["dollars", "Dollars"], ["shares", "Shares"]]} onChange={(v) => edit(() => { setUnit(v); setAmount(""); })} />

      <div>
        <label htmlFor={`${id}-amount`} className="text-sm font-medium">
          {unit === "dollars" ? "Amount in dollars" : "Number of shares"}
        </label>
        <input
          id={`${id}-amount`}
          inputMode="decimal"
          autoComplete="off"
          value={amount}
          onChange={(e) => edit(() => setAmount(e.target.value.trim()))}
          aria-invalid={fieldError ? true : undefined}
          aria-describedby={`${id}-avail${err ? ` ${err}` : ""}`}
          placeholder={unit === "dollars" ? "0.00" : "0"}
          className={FIELD}
        />
        <p id={`${id}-avail`} className="mt-1 flex flex-wrap items-center justify-between gap-x-3 text-sm text-ink-secondary">
          <span>{side === "buy" ? "Available cash" : "Available to sell"}: {available}</span>
          {side === "sell" && sellable > 0 ? (
            <button
              type="button"
              onClick={() => edit(() => { setUnit("shares"); setAmount(String(sellable)); })}
              className="inline-flex min-h-11 items-center px-2 font-semibold text-ink underline underline-offset-2"
            >
              Sell all
            </button>
          ) : null}
        </p>
        {fieldError ? (
          <p id={err} role="alert" className="mt-1 text-sm text-critical">
            {fieldError}
          </p>
        ) : null}
      </div>

      {type === "limit" ? (
        <div>
          <label htmlFor={`${id}-limit`} className="text-sm font-medium">
            Limit price
          </label>
          <input id={`${id}-limit`} inputMode="decimal" autoComplete="off" value={limit} onChange={(e) => edit(() => setLimit(e.target.value.trim()))} placeholder="0.00" className={FIELD} />
        </div>
      ) : null}

      <p className="flex justify-between gap-3">
        <span className="text-ink-secondary">{side === "buy" ? "Estimated cost" : "Estimated proceeds"}</span>
        <span className="font-semibold tabular-nums">{estimate == null ? "–" : usd2(estimate)}</span>
      </p>
      <p className="-mt-2 text-sm text-ink-secondary">
        Estimated from {type === "limit" ? "your limit price" : priceTime ? `the latest price, ${usd2(price)}, as of ${clock(priceTime)}` : `the last close, ${usd2(price)}`}.
        {type === "market" ? ` A market order ${fillWording(marketOpen)}.` : ""}
      </p>

      <button type="submit" className={`${APP_PRIMARY} w-full`}>
        Review order
      </button>
    </form>
  );
}
