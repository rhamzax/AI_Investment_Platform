"use client";

import { useEffect, useRef, useState } from "react";

import { ApiError, apiFetch } from "@/lib/api";

export type TickerMatch = {
  ticker: string;
  company_name: string;
  exchange: string | null;
};

export function TickerSearchInput({
  selected,
  onSelect,
}: {
  selected: TickerMatch | null;
  onSelect: (match: TickerMatch | null) => void;
}) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<TickerMatch[]>([]);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [searchError, setSearchError] = useState("");
  const containerRef = useRef<HTMLDivElement>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  // Bumped on every keystroke/select so a slow, older search can't overwrite newer results.
  const searchId = useRef(0);

  // Searching starts from the typing event, not from an effect that sets state.
  function cancelSearch() {
    searchId.current += 1;
    if (timer.current) clearTimeout(timer.current);
  }

  function handleChange(value: string) {
    setQuery(value);
    cancelSearch();
    if (value.trim().length < 1) {
      setResults([]);
      setSearchError("");
      setLoading(false);
      return;
    }
    setLoading(true);
    const id = searchId.current;
    timer.current = setTimeout(async () => {
      let found: TickerMatch[] = [];
      let message = "";
      try {
        const res = await apiFetch(`/tickers/search?q=${encodeURIComponent(value)}`);
        const body = await res.json();
        found = body.results ?? [];
      } catch (err) {
        // The server's own text for a 403; otherwise leave found empty ("No matches.").
        if (err instanceof ApiError && err.status === 403) message = err.message;
      }
      if (id !== searchId.current) return;
      setResults(found);
      setSearchError(message);
      setOpen(true);
      setLoading(false);
    }, 300);
  }

  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
    },
    [],
  );

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  return (
    <div ref={containerRef} className="relative">
      {selected ? (
        <div className="mt-1 flex items-center justify-between rounded-lg border border-line bg-page px-3 py-2 text-sm">
          <span>
            <span className="font-semibold">{selected.ticker}</span>{" "}
            <span className="text-ink-muted">{selected.company_name}</span>
          </span>
          <button
            type="button"
            onClick={() => {
              onSelect(null);
              setQuery("");
              setResults([]);
            }}
            aria-label="Clear ticker"
            className="text-ink-muted hover:text-ink"
          >
            ✕
          </button>
        </div>
      ) : (
        <input
          value={query}
          onChange={(e) => handleChange(e.target.value)}
          aria-label="Ticker"
          onFocus={() => results.length > 0 && setOpen(true)}
          placeholder="Search company or ticker…"
          autoComplete="off"
          required
          className="mt-1 w-full rounded-lg border border-line bg-page px-3 py-2 text-sm outline-none focus:border-accent"
        />
      )}

      {open && !selected ? (
        <div className="absolute z-10 mt-1 w-full overflow-hidden rounded-lg border border-line bg-card shadow-lg">
          {loading ? (
            <p className="px-3 py-2 text-xs text-ink-muted">Searching…</p>
          ) : results.length === 0 ? (
            <p className="px-3 py-2 text-xs text-ink-muted">
              {searchError ||
                (query.trim().length > 0 ? "No matches." : "Start typing a company or ticker.")}
            </p>
          ) : (
            results.map((match) => (
              <button
                type="button"
                key={match.ticker}
                onClick={() => {
                  cancelSearch();
                  setLoading(false);
                  onSelect(match);
                  setOpen(false);
                }}
                className="flex w-full items-center justify-between px-3 py-2 text-left text-sm hover:bg-card-hover"
              >
                <span>
                  <span className="font-semibold">{match.ticker}</span>{" "}
                  <span className="text-ink-muted">{match.company_name}</span>
                </span>
                {match.exchange ? (
                  <span className="text-xs text-ink-muted">{match.exchange}</span>
                ) : null}
              </button>
            ))
          )}
        </div>
      ) : null}
    </div>
  );
}
