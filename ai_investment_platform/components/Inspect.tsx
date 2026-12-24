"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";

import { BacktestChart } from "@/components/BacktestChart";
import { DayPanel } from "@/components/DayPanel";
import { StockChart } from "@/components/StockChart";
import { Workings } from "@/components/Workings";
import { day as fmtDay } from "@/lib/format";
import { useInspect, useLoaded } from "@/lib/inspect";
import type { CurvePoint, TradeRow } from "@/lib/m1Types";

const BTN = "inline-flex min-h-11 min-w-11 items-center justify-center rounded-xl bg-action-2 text-action-2-ink disabled:opacity-50 enabled:hover:bg-action-2-hover";
const INPUT = "min-h-11 rounded-xl border border-field-edge bg-page px-3 text-ink";

const Pulse = ({ h }: { h: string }) => <div className={`animate-pulse rounded-xl bg-neutral-surface ${h}`} />;

function StockView({ test, tickers, dates, sel, onPick }: { test: ReturnType<typeof useInspect>; tickers: string[]; dates: string[]; sel: number; onPick: (i: number) => void }) {
  const [ticker, setTicker] = useState(tickers[0]);
  const [width, setWidth] = useState(0);
  const measure = useCallback((el: HTMLElement | null) => {
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setWidth(Math.round(e.contentRect.width)));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const s = useLoaded(ticker, test.stock);
  return (
    <section aria-labelledby="stock-h" className="grid gap-3">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 id="stock-h" className="text-base font-semibold">
          {ticker} and the numbers the rules read
        </h2>
        {tickers.length > 1 ? (
          <label className="grid gap-1 text-sm text-ink-secondary">
            Stock
            <select className={INPUT} value={ticker} onChange={(e) => setTicker(e.target.value)}>
              {tickers.map((t) => (
                <option key={t}>{t}</option>
              ))}
            </select>
          </label>
        ) : null}
      </div>
      <div ref={measure} aria-busy={s.loading}>
        {s.loading ? <Pulse h="h-72" /> : null}
        {s.error ? (
          <p className="grid justify-items-start gap-2">
            {s.error}
            <button type="button" className={`${BTN} px-4`} onClick={s.retry}>
              Try again
            </button>
          </p>
        ) : null}
        {s.data ? <StockChart s={s.data} dates={dates} sel={sel} onPick={onPick} width={width} /> : null}
      </div>
    </section>
  );
}

// Inspect a test day by day, from the saved daily record. Until it loads, and when it is missing or closed,
// the weekly chart stays and one plain line says why.
export function Inspect({
  testId,
  curve,
  splitDate,
  trades,
  onDates,
}: {
  testId: string;
  curve: CurvePoint[];
  splitDate: string;
  trades: TradeRow[];
  onDates?: (d: { builtEnd: string; heldStart: string | null }) => void; // the route's own dates, for the page's labels
}) {
  const api = useInspect(testId);
  const { details } = api;
  const work = details?.data?.workings;
  useEffect(() => {
    if (work) onDates?.({ builtEnd: work.in_sample.end_date, heldStart: work.held_out?.start_date ?? null });
  }, [work, onDates]);
  const dates = details?.data?.dates;
  const [pickedDay, setPicked] = useState<number | null>(null);
  const sel = dates ? Math.min(pickedDay ?? dates.length - 1, dates.length - 1) : 0;
  const date = dates ? dates[sel] : null;
  const d = useLoaded(date, api.day, api.wait);

  // The days either side are fetched once the pick settles, so Previous and Next feel instant.
  const { day: fetchDay } = api;
  useEffect(() => {
    if (!dates) return;
    const t = setTimeout(() => [dates[sel - 1], dates[sel + 1]].forEach((x) => x && fetchDay(x)), 300);
    return () => clearTimeout(t);
  }, [dates, sel, fetchDay]);

  const daily = useMemo<CurvePoint[] | null>(
    () => (details?.data ? details.data.dates.map((t, i) => ({ date: t, strategy: details.data!.strategy[i], spy: details.data!.spy[i], qqq: details.data!.qqq?.[i] ?? null })) : null),
    [details],
  );

  if (!details || !details.data || !daily) {
    return (
      <div className="grid gap-3" aria-busy={!details}>
        <BacktestChart curve={curve} splitDate={splitDate} trades={trades} />
        {!details ? (
          <p className="text-sm text-ink-secondary">Loading each day of the test…</p>
        ) : (
          <p className="grid justify-items-start gap-2 text-sm text-ink-secondary">
            {details.error}
            {details.kind === "failed" ? (
              <button type="button" className={`${BTN} px-4 text-base`} onClick={api.retry}>
                Try again
              </button>
            ) : null}
          </p>
        )}
      </div>
    );
  }

  const info = details.data;
  const last = dates!.length - 1;
  const setByDate = (v: string) => {
    const k = dates!.findIndex((x) => x >= v);
    if (v) setPicked(k < 0 ? last : k);
  };

  return (
    <div className="grid gap-8 min-[900px]:grid-cols-[minmax(0,1fr)_22rem] min-[900px]:items-start min-[900px]:gap-x-10">
      <div className="grid gap-3 min-[900px]:col-start-1">
        <BacktestChart curve={daily} splitDate={info.split_date} trades={trades} pick={{ index: sel, set: setPicked }} />
        <p className="text-sm text-ink-secondary">Drag across the chart, or use the arrow keys, to pick a day. The panel shows what happened on it.</p>
      </div>

      <section
        aria-labelledby="day-h"
        className="grid content-start gap-4 rounded-2xl bg-card p-4 min-[900px]:sticky min-[900px]:top-6 min-[900px]:col-start-2 min-[900px]:row-span-2 min-[900px]:row-start-1 min-[900px]:p-5"
      >
        <div className="flex items-center gap-1">
          <button type="button" className={BTN} disabled={sel === 0} onClick={() => setPicked(sel - 1)} aria-label="Previous day">
            <ChevronLeft aria-hidden="true" />
          </button>
          <h2 id="day-h" className="flex-1 text-center text-base font-semibold tabular-nums">
            {fmtDay(date)}
          </h2>
          <button type="button" className={BTN} disabled={sel === last} onClick={() => setPicked(sel + 1)} aria-label="Next day">
            <ChevronRight aria-hidden="true" />
          </button>
        </div>
        <label className="grid gap-1 text-sm text-ink-secondary">
          Go to a date
          <input type="date" className={INPUT} value={date ?? ""} min={dates![0]} max={dates![last]} onChange={(e) => setByDate(e.target.value)} />
        </label>
        <p role="status" className="sr-only">
          {d.data ? `${fmtDay(d.data.date)}. ${d.data.summary}` : ""}
        </p>
        <div aria-busy={d.loading}>
          {d.loading && !d.last ? (
            <div className="grid gap-3">
              <Pulse h="h-5 w-2/3" />
              <Pulse h="h-24" />
              <Pulse h="h-32" />
            </div>
          ) : null}
          {d.loading && d.last ? (
            <div className="grid gap-3 opacity-60">
              <p className="text-sm">
                Showing {fmtDay(d.last.date)}. Loading {fmtDay(date)}…
              </p>
              <DayPanel d={d.last} costs={info.workings.slippage} />
            </div>
          ) : null}
          {d.error ? (
            <p className="grid justify-items-start gap-2">
              {d.error}
              <button type="button" className={`${BTN} px-4`} onClick={d.retry}>
                Try again
              </button>
            </p>
          ) : null}
          {d.data ? <DayPanel d={d.data} costs={info.workings.slippage} /> : null}
        </div>
      </section>

      <div className="grid gap-8 min-[900px]:col-start-1">
        {info.tickers.length > 0 ? <StockView test={api} tickers={info.tickers} dates={info.dates} sel={sel} onPick={setPicked} /> : null}
        <Workings details={info} />
      </div>
    </div>
  );
}
