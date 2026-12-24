"use client";

import Link from "next/link";
import { X } from "lucide-react";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";

import { APP_PRIMARY, APP_SECONDARY } from "@/components/AuthCard";
import { Disclaimer } from "@/components/Disclaimer";
import { LineChart } from "@/components/LineChart";
import { LoadError, Loading } from "@/components/Notices";
import { OrderForm, type OrderDraft } from "@/components/OrderForm";
import { Badge } from "@/components/StockRow";
import { RANGES, type PaperAccount, type Range, type StockChart, type StockDetail } from "@/lib/brokerTypes";
import { clock, compact, day, NONE, plainNumber, signedPercent, signedUsd, tonePercent, toneUsd, usd2 } from "@/lib/format";
import { useApi } from "@/lib/useApi";

const DESKTOP = "(min-width: 900px)";
const CARD = "rounded-2xl border border-line bg-card p-5";

function useDesktop() {
  return useSyncExternalStore(
    (cb) => {
      const m = window.matchMedia(DESKTOP);
      m.addEventListener("change", cb);
      return () => m.removeEventListener("change", cb);
    },
    () => window.matchMedia(DESKTOP).matches,
    () => true,
  );
}

// The change over the picked range. It sits right under the "today" line in the header.
function RangeChange({ range, data }: { range: Range; data: StockChart }) {
  return (
    <p className="font-semibold tabular-nums">
      <span className={tonePercent(data.change_pct)}>
        {signedUsd(data.change)} ({signedPercent(data.change_pct)})
      </span>{" "}
      <span className="font-normal text-ink-secondary">{range === "1D" ? "this session" : `past ${range}`}</span>
    </p>
  );
}

function Chart({ ticker, range, setRange, chart }: { ticker: string; range: Range; setRange: (r: Range) => void; chart: ReturnType<typeof useApi<StockChart>> }) {
  const { data, error, loading, reload } = chart;
  const tone = data ? tonePercent(data.change_pct) : "";
  return (
    <section aria-label="Price chart" className="grid gap-3">
      {loading ? <div aria-busy="true" className="aspect-[640/220] animate-pulse rounded-2xl bg-neutral-surface" /> : null}
      {error ? <LoadError message={error} onRetry={reload} /> : null}
      {data && data.points.length === 0 ? (
        <p className="rounded-2xl bg-card p-5 text-ink-secondary">
          {range === "1D" ? "There are no minute prices for the latest session. Pick another range." : "There are no prices for this range yet."}
        </p>
      ) : null}
      {data && data.points.length > 0 ? (
        <>
          <LineChart
            key={range}
            label={`${ticker} ${range === "1D" ? "prices" : "closing prices"}, ${range}`}
            tone={tone === "text-good" ? "good" : tone === "text-critical" ? "critical" : "neutral"}
            points={data.points.map((p) => ({ date: p.date, value: Number(p.close) }))}
          />
        </>
      ) : null}
      <div role="group" aria-label="Chart range" className="grid grid-cols-6 gap-1 rounded-full bg-neutral-surface p-1">
        {RANGES.map((r) => (
          <button
            key={r}
            type="button"
            aria-pressed={range === r}
            onClick={() => setRange(r)}
            className="min-h-11 rounded-full text-sm font-semibold text-ink-secondary aria-pressed:bg-action aria-pressed:text-action-ink"
          >
            {r}
          </button>
        ))}
      </div>
    </section>
  );
}

function Position({ account, ticker }: { account: ReturnType<typeof useApi<PaperAccount>>; ticker: string }) {
  const h = account.data?.holdings.find((x) => x.ticker === ticker);
  if (!h) return null;
  const rows: [string, string, string?][] = [
    ["Shares", plainNumber(h.shares)],
    ["Market value", usd2(h.value)],
    ["Average cost", usd2(h.average_cost)],
    ["Today", `${signedUsd(h.day_change)} (${signedPercent(h.day_change_pct)})`, toneUsd(h.day_change)],
    ["Total return", `${signedUsd(h.total_return)} (${signedPercent(h.total_return_pct)})`, toneUsd(h.total_return)],
  ];
  return (
    <section aria-labelledby="pos" className={CARD}>
      <h2 id="pos" className="font-semibold">
        Your position
      </h2>
      <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-2">
        {rows.map(([k, v, c]) => (
          <div key={k} className="contents">
            <dt className="text-ink-secondary">{k}</dt>
            <dd className={`text-right tabular-nums ${c ?? ""}`}>{v}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

const ABOUT_SHORT = 320;
const SENTENCE_END = /[.!?](?=\s|$)/g;

// Text ending at a full stop: the last sentence that fits in `max` characters, or the first sentence when even that is longer.
// The service cuts long text at a fixed length, so the end of `text` can be a half sentence: that part is dropped.
function endAtSentence(text: string, max: number) {
  const ends = [...text.matchAll(SENTENCE_END)].map((m) => m.index + 1);
  if (ends.length === 0) return text;
  return text.slice(0, ends.filter((e) => e <= max).at(-1) ?? ends[0]).trim();
}

function About({ text }: { text: string }) {
  const [more, setMore] = useState(false);
  const whole = endAtSentence(text, text.length);
  const short = endAtSentence(text, ABOUT_SHORT);
  const long = short.length < whole.length;
  return (
    <>
      <p className="mt-2 max-w-prose whitespace-pre-line text-ink-secondary">{more ? whole : short}</p>
      {long ? (
        <button
          type="button"
          aria-expanded={more}
          onClick={() => setMore(!more)}
          className="min-h-11 rounded-full px-1 font-semibold underline underline-offset-4"
        >
          {more ? "Show less" : "Show more"}
        </button>
      ) : null}
    </>
  );
}

function KeyNumbers({ s }: { s: StockDetail }) {
  const rows: [string, string][] = [
    ["Open", usd2(s.open)],
    ["High", usd2(s.high)],
    ["Low", usd2(s.low)],
    ["Volume", compact(s.volume)],
    ["52-week high", usd2(s.high_52w)],
    ["52-week low", usd2(s.low_52w)],
    ["Market cap", compact(s.market_cap, "$")],
    ["P/E ratio", s.pe_ratio == null ? NONE : Number(s.pe_ratio).toFixed(2)],
    ["Dividend yield", s.dividend_yield == null ? NONE : `${Number(s.dividend_yield).toFixed(2)}%`],
  ];
  return (
    <section aria-labelledby="keys">
      <h2 id="keys" className="font-semibold">
        Key numbers
      </h2>
      <dl className="mt-2 grid gap-x-8 sm:grid-cols-2">
        {rows.map(([k, v]) => (
          <div key={k} className="flex min-h-11 items-center justify-between gap-3 border-b border-line">
            <dt className="text-ink-secondary">{k}</dt>
            <dd className="font-medium tabular-nums">{v}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

// The order box. It needs the account (cash and shares) before it can say what is available.
function OrderPanel({ s, account, side, draft, onDraft, onClose }: { s: StockDetail; account: ReturnType<typeof useApi<PaperAccount>>; side: "buy" | "sell"; draft: OrderDraft | null; onDraft: (d: OrderDraft) => void; onClose?: () => void }) {
  if (account.loading) return <Loading rows={3} />;
  if (account.error || !account.data) return <LoadError message={account.error ?? "We couldn't load your account."} onRetry={account.reload} />;
  return (
    <OrderForm ticker={s.ticker} name={s.company_name} price={s.price} priceTime={s.price_time} marketOpen={s.market_open} account={account.data} initialSide={side} draft={draft} onDraft={onDraft} onPlaced={account.refresh} onClose={onClose} />
  );
}

export function StockView({ ticker }: { ticker: string }) {
  const stock = useApi<StockDetail>(`/market/stocks/${encodeURIComponent(ticker)}`);
  const account = useApi<PaperAccount>("/paper/account");
  const [range, setRange] = useState<Range>("1M"); // 1D is first in the control but not the start: it is empty when the market has not opened
  const chart = useApi<StockChart>(`/market/stocks/${encodeURIComponent(ticker)}/chart?range=${range}`);
  const desktop = useDesktop();
  const sheet = useRef<HTMLDialogElement>(null);
  const [side, setSide] = useState<"buy" | "sell">("buy");
  const [sheetKey, setSheetKey] = useState(0);
  const [sheetOpen, setSheetOpen] = useState(false);
  // The order form is rebuilt when the width crosses 900 px: this keeps what was typed.
  const [draft, setDraft] = useState<OrderDraft | null>(null);

  // The dialog is native: it traps focus and closes on Escape.
  useEffect(() => {
    const d = sheet.current;
    if (sheetOpen && d && !d.open) d.showModal();
  }, [sheetOpen]);

  const s = stock.data;
  const open = (v: "buy" | "sell") => {
    setSide(v);
    setDraft((d) => d && { ...d, side: v });
    setSheetKey((k) => k + 1);
    setSheetOpen(true);
  };
  const close = () => {
    sheet.current?.close();
    setSheetOpen(false);
    setDraft(null);
  };

  return (
    <div className="mx-auto w-full max-w-6xl px-5 py-6 text-sm min-[900px]:px-6 min-[900px]:py-12">
      <Link href="/explore" className="inline-flex min-h-11 items-center text-ink-secondary hover:text-ink">
        ← Explore
      </Link>

      {stock.loading ? <Loading rows={5} /> : null}
      {stock.error ? <LoadError message={stock.error} onRetry={stock.reload} /> : null}

      {s ? (
        <div className="mt-2 grid items-start gap-8 min-[900px]:grid-cols-[minmax(0,1fr)_20rem]">
          <div className="grid min-w-0 gap-6">
            <header className="grid gap-3">
              <div className="flex items-center gap-3">
                <Badge ticker={s.ticker} />
                <div className="min-w-0">
                  {/* the name and about text come from the market-data service: plain text only */}
                  <h1 className="truncate text-xl font-semibold tracking-tight">{s.company_name}</h1>
                  <p className="text-ink-secondary">
                    {s.ticker}
                    {s.exchange ? ` · ${s.exchange}` : ""}
                    {s.kind === "etf" ? " · Fund" : ""}
                  </p>
                </div>
              </div>
              <div>
                <p className="flex flex-wrap items-baseline gap-x-3">
                  <span className="text-3xl font-semibold tracking-tight tabular-nums">{usd2(s.price)}</span>
                  <span className="text-ink-secondary">
                    {s.price_time ? `As of ${clock(s.price_time)}, can be delayed` : `As of ${day(s.as_of)} close`}
                  </span>
                </p>
                <div className="mt-1 grid gap-0.5 text-sm">
                  <p className={`font-semibold tabular-nums ${toneUsd(s.day_change)}`}>
                    {signedUsd(s.day_change)} ({signedPercent(s.day_change_pct)}) <span className="font-normal text-ink-secondary">today</span>
                  </p>
                  {chart.data && chart.data.points.length > 0 ? <RangeChange range={range} data={chart.data} /> : null}
                </div>
              </div>
            </header>

            <Chart ticker={s.ticker} range={range} setRange={setRange} chart={chart} />
            <Position account={account} ticker={s.ticker} />
            <KeyNumbers s={s} />
            {s.about ? (
              <section aria-labelledby="about">
                <h2 id="about" className="font-semibold">
                  About
                </h2>
                <About text={s.about} />
              </section>
            ) : null}
            <p className="text-ink-secondary">
              {s.price_time
                ? "The price shown is the latest we have and can be delayed. It is not a live quote. Open, high, low, volume and 52-week figures are from the last close."
                : "Prices are the last closing prices, not live quotes."}
            </p>
            <Disclaimer />
          </div>

          {desktop ? (
            <aside aria-label="Place an order" className={`${CARD} sticky top-6`}>
              <OrderPanel s={s} account={account} side="buy" draft={draft} onDraft={setDraft} />
            </aside>
          ) : (
            <>
              {/* Above the tab bar (64 px). The page has room at the end so nothing hides behind it. */}
              <div className="fixed inset-x-0 bottom-[calc(64px+env(safe-area-inset-bottom))] z-10 grid grid-cols-2 gap-3 bg-page px-4 py-2 shadow-[0_-1px_0_var(--border)]">
                <button type="button" onClick={() => open("buy")} className={`${APP_PRIMARY} w-full`}>
                  Buy
                </button>
                <button type="button" onClick={() => open("sell")} className={`${APP_SECONDARY} w-full`}>
                  Sell
                </button>
              </div>
              <div className="h-16" aria-hidden="true" />
              {sheetOpen ? (
                <dialog
                  ref={sheet}
                  aria-label={`Order ${s.ticker}`}
                  onClose={() => {
                    setSheetOpen(false);
                    setDraft(null);
                  }}
                  className="m-0 mt-auto max-h-[92dvh] w-full max-w-none overflow-y-auto rounded-t-3xl bg-page p-5 text-ink backdrop:bg-black/60"
                >
                  <div className="mb-3 flex items-center justify-between">
                    <p className="font-semibold">{s.company_name}</p>
                    <button type="button" onClick={close} aria-label="Close" className="inline-flex size-11 items-center justify-center rounded-full hover:bg-card-hover">
                      <X size={20} aria-hidden="true" />
                    </button>
                  </div>
                  <OrderPanel key={sheetKey} s={s} account={account} side={side} draft={draft} onDraft={setDraft} onClose={close} />
                </dialog>
              ) : null}
            </>
          )}
        </div>
      ) : null}
    </div>
  );
}
