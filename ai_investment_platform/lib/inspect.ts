"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError, apiFetch } from "@/lib/api";
import { detailText, NETWORK_ERROR } from "@/lib/m1Api";

// Shapes of GET /backtests/{id}/details, /days/{date} and /tickers/{ticker}
// (backend/tests/fixtures/m1_23_*.json). Every number is the backtester's own.
export type Fall = { peak_date: string | null; peak: number; trough_date: string | null; trough: number; fall: number; pct: number };
export type SharpeWork = { returns: number; mean_daily: number | null; sd_daily: number | null; value: number | null };
export type Period = {
  start_value: number;
  end_value: number;
  return: number;
  return_pct: number;
  drawdown: Fall;
  sharpe: SharpeWork;
};
export type Working = Period & {
  start_date: string;
  end_date: string;
  trades: number;
  wins: number;
  win_rate_pct: number | null;
  spy: Period;
  vs_spy_points?: number;
};
export type Details = {
  dates: string[];
  strategy: number[];
  spy: number[];
  qqq?: (number | null)[]; // sent from M2-5 on; older responses have none
  tickers: string[];
  split_date: string;
  max_positions?: number;
  workings: {
    in_sample: Working;
    held_out: Working | null;
    spy_buy?: { date: string; shares: number; raw_price: number; price: number; cash_left: number };
    slippage?: { paid: number; fills: number; buy_pct: number; sell_pct: number };
  };
};

export type Condition = {
  ticker: string;
  group: "entry" | "exit";
  held: boolean;
  // A comparison:
  left?: string;
  left_value?: number | null;
  op?: string;
  right?: string | number;
  right_value?: number | null;
  prev_left?: number | null;
  prev_right?: number | null;
  // A limit (stop_loss_pct, gain_target_pct, max_holding_days):
  rule?: string;
  limit?: number;
  close?: number;
  level?: number;
  days_held?: number;
};
export type Day = {
  date: string;
  period: "in_sample" | "held_out";
  strategy_value: number;
  spy_value: number;
  cash: number;
  holdings: { ticker: string; shares: number; close: number; value: number; buy_date: string; buy_price: number; days_held: number }[];
  fills: {
    ticker: string;
    side: "buy" | "sell";
    at: string;
    shares: number;
    raw_price: number;
    price: number;
    slippage?: number;
    cash_change?: number;
    decided: string;
    reason: string | null;
  }[];
  decisions: { ticker: string; side: string; outcome: string; rank: number | null; fills_on: string | null }[];
  entry_rule: "all" | "any";
  exit_rule: "all" | "any";
  conditions: Condition[];
  summary: string;
};
export type StockSeries = {
  ticker: string;
  dates: string[];
  close: (number | null)[];
  lines: Record<string, (number | null)[]>;
  panels: Record<string, (number | null)[]>;
  levels: { panel: string; value: number; label: string }[];
  markers: { date: string; side: "buy" | "sell"; at?: string; price: number }[];
};

// Why a test shows no day by day view. Not owner / not signed up for it: one plain line, never an error box.
export const NO_ACCESS = "Day-by-day detail is not open to your account yet.";
export const NO_DETAILS = "Run this test again to see each day.";

type Load<T> = { data?: T; error?: string; kind?: "none" | "closed" | "failed" };

async function get<T>(path: string): Promise<Load<T>> {
  try {
    const res = await apiFetch(path);
    const body: unknown = await res.json().catch(() => null);
    if (res.ok && body != null) return { data: body as T };
    const rec = (body ?? {}) as Record<string, unknown>;
    if (rec.code === "no_details") return { kind: "none", error: NO_DETAILS };
    return { kind: "failed", error: detailText(rec, "We couldn't load this. Try again.") };
  } catch (err) {
    if (err instanceof ApiError && err.status === 403) return { kind: "closed", error: NO_ACCESS };
    return { kind: "failed", error: NETWORK_ERROR };
  }
}

// Loads the details once. Days and stocks are fetched when asked for, then kept, so going back is instant.
export function useInspect(testId: string) {
  const [details, setDetails] = useState<Load<Details> | null>(null);
  const [attempt, setAttempt] = useState(0);
  const days = useRef(new Map<string, Promise<Load<Day>>>());
  const stocks = useRef(new Map<string, Promise<Load<StockSeries>>>());

  useEffect(() => {
    let live = true;
    get<Details>(`/backtests/${testId}/details`).then((r) => live && setDetails(r));
    return () => {
      live = false;
    };
  }, [testId, attempt]);

  const cached = useCallback(
    <T,>(store: Map<string, Promise<Load<T>>>, key: string, path: string) => {
      let p = store.get(key);
      if (!p) {
        p = get<T>(path).then((r) => {
          if (!r.data) store.delete(key); // a failure is tried again next time
          return r;
        });
        store.set(key, p);
      }
      return p;
    },
    [],
  );
  const day = useCallback((d: string) => cached(days.current, d, `/backtests/${testId}/days/${d}`), [cached, testId]);
  const stock = useCallback((t: string) => cached(stocks.current, t, `/backtests/${testId}/tickers/${encodeURIComponent(t)}`), [cached, testId]);
  // While dragging, a day that is not saved yet waits a moment, so a sweep over the chart asks for the day it stops on.
  const wait = useCallback((d: string) => (days.current.has(d) ? 0 : 120), []);
  const retry = () => {
    setDetails(null);
    setAttempt((n) => n + 1);
  };
  return { details, day, stock, wait, retry };
}

// Loads one cached thing into state. `key` null waits. Shows loading until the right one has arrived.
export function useLoaded<T>(key: string | null, load: (k: string) => Promise<Load<T>>, delay: (k: string) => number = () => 0) {
  const [got, setGot] = useState<{ key: string; r: Load<T> } | null>(null);
  const [tries, setTries] = useState(0);
  useEffect(() => {
    if (!key) return;
    let live = true;
    const t = setTimeout(() => load(key).then((r) => live && setGot({ key, r })), delay(key));
    return () => {
      live = false;
      clearTimeout(t);
    };
  }, [key, load, delay, tries]);
  const r = got && got.key === key ? got.r : null;
  // `last` is the previous thing that loaded: shown dimmed while the next arrives, so the panel does not flash empty.
  return { data: r?.data, last: got?.r.data, error: r?.error, loading: !!key && !r, retry: () => setTries((n) => n + 1) };
}
