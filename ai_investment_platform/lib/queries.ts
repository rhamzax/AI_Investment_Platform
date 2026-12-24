import type { SupabaseClient } from "@supabase/supabase-js";

import type {
  AgentRunRow,
  BacktestRow,
  PaperRow,
  ResultData,
  UsageRow,
  StrategyDetail,
  StrategySummary,
  StrategyVersionRow,
} from "@/lib/m1Types";
import type { DailyPrice, Memo, Position, Thesis } from "@/lib/types";

// ---- M1 reads. The tables and routes do not exist yet, so these return SAMPLE rows in development
// and nothing in production (the pages then show Not found). To make them real, replace the body of
// each function below with a Supabase read, then delete `samples` and SAMPLES_ON. Nothing else changes.
export const SAMPLES_ON = process.env.NODE_ENV !== "production";

async function samples(db: SupabaseClient) {
  void db; // the real reads use it
  // The literal check lets the build drop the dynamic import, so sample rows never ship to production.
  if (process.env.NODE_ENV === "production") return null;
  return import("@/lib/sampleRows");
}

const newest = (rows: BacktestRow[]) =>
  [...rows].sort((a, b) => b.created_at.localeCompare(a.created_at))[0] ?? null;

export async function fetchAgentRun(db: SupabaseClient, id: string): Promise<AgentRunRow | null> {
  const s = await samples(db);
  return s?.sampleRuns().find((r) => r.id === id) ?? null;
}

export async function fetchVersionById(db: SupabaseClient, id: string): Promise<StrategyVersionRow | null> {
  const s = await samples(db);
  return s?.SAMPLE_VERSIONS.find((v) => v.id === id) ?? null;
}

// Usage and paper accounts have no tables yet: sample rows in development, null in production.
export async function fetchUsage(db: SupabaseClient): Promise<UsageRow | null> {
  return (await samples(db))?.SAMPLE_USAGE ?? null;
}

export async function fetchPaper(db: SupabaseClient, id: string): Promise<PaperRow | null> {
  return (await samples(db))?.SAMPLE_PAPER.find((p) => p.id === id) ?? null;
}

export async function fetchStrategies(db: SupabaseClient): Promise<StrategySummary[]> {
  const s = await samples(db);
  if (!s) return [];
  const tests = s.sampleBacktests();
  return s.SAMPLE_STRATEGIES.map((strategy) => {
    const versions = s.SAMPLE_VERSIONS.filter((v) => v.strategy_id === strategy.id);
    const last = versions[versions.length - 1];
    return {
      strategy,
      versions: versions.length,
      changed: last.created_at,
      latest: { version: last.version, backtest: newest(tests.filter((t) => t.strategy_version_id === last.id)) },
    };
  });
}

export async function fetchStrategyDetail(db: SupabaseClient, id: string): Promise<StrategyDetail | null> {
  const s = await samples(db);
  const strategy = s?.SAMPLE_STRATEGIES.find((x) => x.id === id);
  if (!s || !strategy) return null;
  const tests = s.sampleBacktests();
  const versions = s.SAMPLE_VERSIONS.filter((v) => v.strategy_id === id)
    .sort((a, b) => b.version - a.version)
    .map((version) => ({ version, backtest: newest(tests.filter((t) => t.strategy_version_id === version.id)) }));
  return { strategy, versions };
}

// `testId` is the ?test= address part: when it is given, that test is the one shown.
export async function fetchResult(
  db: SupabaseClient,
  id: string,
  n: number,
  testId?: string,
): Promise<ResultData | null> {
  const detail = await fetchStrategyDetail(db, id);
  const found = detail?.versions.find((v) => v.version.version === n);
  if (!detail || !found) return null;
  const s = await samples(db);
  const byId = testId ? s?.sampleBacktests().find((t) => t.id === testId && t.strategy_version_id === found.version.id) : null;
  return {
    strategy: detail.strategy,
    version: found.version,
    versionCount: detail.versions.length,
    backtest: byId ?? found.backtest,
  };
}

export type MemoWithTheses = {
  memo: Memo;
  bull: Thesis | null;
  bear: Thesis | null;
};

export async function fetchMemoWithTheses(
  supabase: SupabaseClient,
  ticker: string,
): Promise<MemoWithTheses | null> {
  const { data: memo } = await supabase
    .from("memos")
    .select("*")
    .eq("ticker", ticker)
    .order("created_at", { ascending: false })
    .limit(1)
    .maybeSingle();
  if (!memo) return null;

  const ids = [memo.bull_thesis_id, memo.bear_thesis_id].filter(
    (id): id is string => Boolean(id),
  );
  const { data: theses } = await supabase.from("theses").select("*").in("id", ids);

  return {
    memo,
    bull: theses?.find((t) => t.stance === "bull") ?? null,
    bear: theses?.find((t) => t.stance === "bear") ?? null,
  };
}

export async function fetchDailyPrices(
  supabase: SupabaseClient,
  tickers: string[],
): Promise<DailyPrice[]> {
  if (tickers.length === 0) return [];
  const { data, error } = await supabase
    .from("daily_prices")
    .select("*")
    .in("ticker", tickers)
    .order("date", { ascending: true });
  if (error) throw new Error(error.message);
  return data ?? [];
}

export function latestPriceByTicker(prices: DailyPrice[]): Record<string, DailyPrice> {
  const latest: Record<string, DailyPrice> = {};
  for (const price of prices) {
    // prices is ascending by date, so the last write per ticker is the latest
    latest[price.ticker] = price;
  }
  return latest;
}

export async function fetchCompanyNames(
  supabase: SupabaseClient,
  tickers: string[],
): Promise<Record<string, string>> {
  if (tickers.length === 0) return {};
  const { data, error } = await supabase
    .from("tickers")
    .select("ticker, company_name")
    .in("ticker", tickers);
  if (error) throw new Error(error.message);

  const names: Record<string, string> = {};
  for (const row of data ?? []) names[row.ticker] = row.company_name;
  return names;
}

export type RankedMemo = Memo & { company_name: string };

// Latest memo per ticker, across every ticker ever researched (not just
// current positions), ranked by confidence — this is what /explore shows.
export async function fetchTopMemosByConfidence(
  supabase: SupabaseClient,
  limit = 20,
): Promise<RankedMemo[]> {
  const { data, error } = await supabase
    .from("memos")
    .select("*")
    .order("created_at", { ascending: false });
  if (error) throw new Error(error.message);

  const latestByTicker = new Map<string, Memo>();
  for (const memo of data ?? []) {
    if (!latestByTicker.has(memo.ticker)) latestByTicker.set(memo.ticker, memo);
  }

  const ranked = [...latestByTicker.values()]
    .filter((m) => m.confidence != null)
    .sort((a, b) => (b.confidence ?? 0) - (a.confidence ?? 0))
    .slice(0, limit);

  const names = await fetchCompanyNames(supabase, ranked.map((m) => m.ticker));
  return ranked.map((memo) => ({ ...memo, company_name: names[memo.ticker] ?? memo.ticker }));
}

// Fallback for the realtime subscription: check whether a memo newer than
// `sinceISO` has landed for `ticker` yet. Used to poll after triggering
// "Generate Thesis" so the UI updates even if the websocket event is missed.
export async function fetchLatestMemoSince(
  supabase: SupabaseClient,
  ticker: string,
  sinceISO: string,
): Promise<Memo | null> {
  const { data } = await supabase
    .from("memos")
    .select("*")
    .eq("ticker", ticker)
    .gt("created_at", sinceISO)
    .order("created_at", { ascending: false })
    .limit(1)
    .maybeSingle();
  return data ?? null;
}

export type PortfolioPoint = { date: string; value: number };

// Sums shares * close per date, across whichever tickers have a price row on
// that date. A date only some tickers have priced yet still shows a (partial)
// total rather than being dropped — the simplification to be aware of when
// reading gaps in the series right after a new position is added.
export function buildPortfolioSeries(
  positions: Position[],
  prices: DailyPrice[],
): PortfolioPoint[] {
  const sharesByTicker = new Map(positions.map((p) => [p.ticker, p.shares]));
  const byDate = new Map<string, number>();

  for (const price of prices) {
    const shares = sharesByTicker.get(price.ticker);
    if (!shares) continue;
    byDate.set(price.date, (byDate.get(price.date) ?? 0) + shares * price.close);
  }

  return [...byDate.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([date, value]) => ({ date, value }));
}
