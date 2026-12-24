"use client";

import { Search } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";

import { Badge, ROW, StockRow } from "@/components/StockRow";
import { LoadError, Loading } from "@/components/Notices";
import { Disclaimer } from "@/components/Disclaimer";
import { apiFetch } from "@/lib/api";
import { NETWORK_ERROR } from "@/lib/m1Api";
import type { Explore, ExploreStock, SearchMatch } from "@/lib/brokerTypes";
import { useApi } from "@/lib/useApi";

const CARD = "overflow-hidden rounded-2xl border border-line bg-card divide-y divide-line";

type Found = { q: string; results: SearchMatch[]; error: string };

// Search with results as you type. A combobox: arrow keys move through the results, Enter opens one.
function StockSearch() {
  const router = useRouter();
  const id = useId();
  const [query, setQuery] = useState("");
  const [found, setFound] = useState<Found | null>(null);
  const [active, setActive] = useState(-1);
  const q = query.trim();
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const abort = useRef<AbortController | null>(null);

  function change(value: string) {
    setQuery(value);
    setActive(-1);
    if (timer.current) clearTimeout(timer.current);
    abort.current?.abort();
    const next = value.trim();
    if (!next) return;
    timer.current = setTimeout(async () => {
      const ctl = new AbortController();
      abort.current = ctl;
      let result: Found = { q: next, results: [], error: "" };
      try {
        const res = await apiFetch(`/tickers/search?q=${encodeURIComponent(next)}`, { signal: ctl.signal });
        const body = await res.json().catch(() => ({}));
        result = res.ok ? { q: next, results: body.results ?? [], error: "" } : { ...result, error: "Search is not available right now. Try again." };
      } catch {
        if (ctl.signal.aborted) return;
        result = { ...result, error: NETWORK_ERROR };
      }
      setFound(result);
    }, 250);
  }

  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
      abort.current?.abort();
    },
    [],
  );

  const ready = !!q && found?.q === q;
  const results = ready ? found.results : [];
  const open = (r: SearchMatch) => router.push(`/ticker/${encodeURIComponent(r.ticker)}`);

  function onKey(ev: React.KeyboardEvent) {
    if (ev.key === "ArrowDown" && results.length) setActive((a) => (a + 1) % results.length);
    else if (ev.key === "ArrowUp" && results.length) setActive((a) => (a <= 0 ? results.length - 1 : a - 1));
    else if (ev.key === "Enter" && results.length) open(results[active >= 0 ? active : 0]);
    else if (ev.key === "Escape") change("");
    else return;
    ev.preventDefault();
  }

  const status = !q ? "" : !ready ? "Searching…" : found.error || (results.length ? `${results.length} results` : "No matches.");

  return (
    <div>
      <label htmlFor={`${id}-q`} className="sr-only">
        Search companies and funds
      </label>
      <div className="relative">
        <Search size={20} aria-hidden="true" className="pointer-events-none absolute top-1/2 left-4 -translate-y-1/2 text-ink-secondary" />
        <input
          id={`${id}-q`}
          type="search"
          role="combobox"
          aria-expanded={results.length > 0}
          aria-controls={`${id}-list`}
          aria-autocomplete="list"
          aria-activedescendant={active >= 0 ? `${id}-o${active}` : undefined}
          value={query}
          onChange={(e) => change(e.target.value)}
          onKeyDown={onKey}
          placeholder="Search companies and funds"
          autoComplete="off"
          className="min-h-12 w-full rounded-full border border-field-edge bg-page ps-12 pe-4 text-base text-ink placeholder:text-ink-secondary"
        />
      </div>
      <p role="status" className={q ? "mt-3 text-sm text-ink-secondary" : "sr-only"}>
        {status}
      </p>
      {results.length > 0 ? (
        <ul id={`${id}-list`} role="listbox" aria-label="Search results" className={`mt-2 ${CARD}`}>
          {results.map((r, k) => (
            <li
              key={r.ticker}
              id={`${id}-o${k}`}
              role="option"
              aria-selected={k === active}
              onClick={() => open(r)}
              className={`${ROW} cursor-pointer ${k === active ? "bg-card-hover" : ""}`}
            >
              <Badge ticker={r.ticker} />
              <span className="min-w-0 flex-1">
                {/* names come from the search service: plain text only */}
                <span className="block truncate font-semibold">{r.company_name}</span>
                <span className="block text-xs text-ink-secondary">{r.ticker}</span>
              </span>
              {r.exchange ? <span className="text-xs text-ink-secondary">{r.exchange}</span> : null}
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

function StockList({ title, id, stocks, note }: { title: string; id: string; stocks: ExploreStock[]; note?: string }) {
  if (stocks.length === 0) return null;
  return (
    <section aria-labelledby={id} className="grid gap-2">
      <h2 id={id} className="text-base font-semibold">
        {title}
      </h2>
      {note ? <p className="text-sm text-ink-secondary">{note}</p> : null}
      <div className={CARD}>
        {stocks.map((s) => (
          <StockRow key={s.ticker} ticker={s.ticker} name={s.company_name} price={s.price} pct={s.day_change_pct} spark={s.spark} />
        ))}
      </div>
    </section>
  );
}

export function ExploreView() {
  const { data, error, loading, reload } = useApi<Explore>("/market/explore");
  const empty = data && !data.movers_up.length && !data.movers_down.length && !data.groups.some((g) => g.stocks.length);

  return (
    <div className="mx-auto w-full max-w-5xl px-5 py-6 text-sm min-[900px]:px-6 min-[900px]:py-12">
      <h1 className="text-2xl font-semibold tracking-tight">Explore</h1>
      <p className="mt-1 text-ink-secondary">Find a company or fund, look at its past prices, and try a practice order.</p>

      <div className="mt-6 grid gap-8">
        <StockSearch />
        {loading ? <Loading rows={6} /> : null}
        {error ? <LoadError message={error} onRetry={reload} /> : null}
        {empty ? (
          <p className="rounded-2xl border border-line bg-card p-5 text-ink-secondary">
            No prices are available yet. Search for a company above, or check back soon.
          </p>
        ) : null}
        {data && !empty ? (
          <>
            <div className="grid items-start gap-8 min-[900px]:grid-cols-2">
              <StockList id="up" title="Biggest gains today" stocks={data.movers_up} />
              <StockList id="down" title="Biggest drops today" stocks={data.movers_down} />
            </div>
            <p className="-mt-4 text-ink-secondary">
              Movers are the biggest changes between the last two closing prices, among a fixed list of about 40 large US
              companies and funds. They are not suggestions.
            </p>
            {data.groups.map((g) => (
              <StockList key={g.id} id={`g-${g.id}`} title={g.title} stocks={g.stocks} />
            ))}
          </>
        ) : null}
        <Disclaimer />
      </div>
    </div>
  );
}
