import type { SupabaseClient } from "@supabase/supabase-js";

import type {
  AgentRunRow,
  BacktestRow,
  ResultData,
  UsageRow,
  StrategyDetail,
  StrategyRow,
  StrategySummary,
  StrategyVersionRow,
} from "@/lib/m1Types";
import type { DailyPrice, Memo, Position, Thesis } from "@/lib/types";

// ---- M1 reads: the signed-in user's own rows. The database (RLS) returns only those rows.
// PostgREST says PGRST205 and Postgres says 42P01 when a table is not there yet.
class NotSetUpError extends Error {}
type DbError = { code?: string; message: string };
const unset = (e: DbError) => e.code === "PGRST205" || e.code === "42P01";

function fail(e: DbError): never {
  throw unset(e) ? new NotSetUpError() : new Error(e.message);
}

export type Setup<T> = { ready: true; data: T } | { ready: false };

// Pages wrap each read in this. A missing table gives `ready: false`, which they show as one plain message.
export async function read<T>(load: () => Promise<T>): Promise<Setup<T>> {
  try {
    return { ready: true, data: await load() };
  } catch (e) {
    if (e instanceof NotSetUpError) return { ready: false };
    throw e;
  }
}

export const NOT_SET_UP_MESSAGE = "Saving strategies isn't set up yet";

// Rows come back newest first, so the first match is the newest test of that version.
function newestByVersion(tests: BacktestRow[]) {
  const map = new Map<string, BacktestRow>();
  for (const t of tests) if (!map.has(t.strategy_version_id)) map.set(t.strategy_version_id, t);
  return map;
}

// A bad id in the address is not a server error: it is just not found.
export async function fetchAgentRun(db: SupabaseClient, id: string): Promise<AgentRunRow | null> {
  const { data, error } = await db.from("agent_runs").select("*").eq("id", id).maybeSingle();
  if (error && unset(error)) fail(error);
  return (data as AgentRunRow | null) ?? null;
}

export async function fetchVersionById(db: SupabaseClient, id: string): Promise<StrategyVersionRow | null> {
  const { data, error } = await db.from("strategy_versions").select("*").eq("id", id).maybeSingle();
  if (error && unset(error)) fail(error);
  return (data as StrategyVersionRow | null) ?? null;
}

// Today is the UTC day, as in the `usage` table. Limits are the ones in M1-4 (10 ideas, 50 tests, 25 strategies).
export async function fetchUsage(db: SupabaseClient): Promise<UsageRow> {
  const today = new Date().toISOString().slice(0, 10);
  const [used, saved] = await Promise.all([
    db.from("usage").select("kind, n").eq("day", today),
    db.from("strategies").select("id", { count: "exact", head: true }),
  ]);
  if (used.error) fail(used.error);
  if (saved.error) fail(saved.error);
  const n = (kind: string) => (used.data ?? []).filter((r) => r.kind === kind).reduce((sum, r) => sum + Number(r.n), 0);
  return {
    ideas: { used: n("strategist"), limit: 10 },
    backtests: { used: n("backtest"), limit: 50 },
    saved: { used: saved.count ?? 0, limit: 25 },
    idea_chars: 1000,
  };
}

export async function fetchStrategies(db: SupabaseClient): Promise<StrategySummary[]> {
  const { data: strategies, error } = await db
    .from("strategies")
    .select("*")
    .order("created_at", { ascending: false })
    .limit(25);
  if (error) fail(error);
  if (!strategies?.length) return [];

  const { data: versions, error: vErr } = await db
    .from("strategy_versions")
    .select("id, strategy_id, version, created_at")
    .in("strategy_id", strategies.map((s) => s.id));
  if (vErr) fail(vErr);
  const mine = (id: string) => (versions ?? []).filter((v) => v.strategy_id === id);
  const latestOf = (id: string) => mine(id).reduce((a, b) => (b.version > a.version ? b : a), mine(id)[0]);

  const latestIds = strategies.map((s) => latestOf(s.id)?.id).filter((x): x is string => !!x);
  const { data: tests, error: tErr } = await db
    .from("backtests")
    .select("*")
    .in("strategy_version_id", latestIds)
    .order("created_at", { ascending: false });
  if (tErr) fail(tErr);
  const byVersion = newestByVersion((tests ?? []) as BacktestRow[]);

  return (strategies as StrategyRow[]).flatMap((strategy) => {
    const last = latestOf(strategy.id);
    if (!last) return []; // a strategy is saved with its first version, so this is only a half-written row
    return [{
      strategy,
      versions: mine(strategy.id).length,
      changed: last.created_at,
      latest: { version: last.version, backtest: byVersion.get(last.id) ?? null },
    }];
  });
}

export async function fetchStrategyDetail(db: SupabaseClient, id: string): Promise<StrategyDetail | null> {
  const { data: strategy, error } = await db.from("strategies").select("*").eq("id", id).maybeSingle();
  if (error && unset(error)) fail(error);
  if (!strategy) return null;
  const { data: versions, error: vErr } = await db
    .from("strategy_versions")
    .select("*")
    .eq("strategy_id", id)
    .order("version", { ascending: false });
  if (vErr) fail(vErr);
  if (!versions?.length) return null;
  const { data: tests, error: tErr } = await db
    .from("backtests")
    .select("*")
    .in("strategy_version_id", versions.map((v) => v.id))
    .order("created_at", { ascending: false });
  if (tErr) fail(tErr);
  const byVersion = newestByVersion((tests ?? []) as BacktestRow[]);
  return {
    strategy: strategy as StrategyRow,
    versions: (versions as StrategyVersionRow[]).map((version) => ({ version, backtest: byVersion.get(version.id) ?? null })),
  };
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
  let byId: BacktestRow | null = null;
  if (testId) {
    const { data, error } = await db
      .from("backtests")
      .select("*")
      .eq("id", testId)
      .eq("strategy_version_id", found.version.id)
      .maybeSingle();
    // A wrong id (a bad uuid is an error too) or another version's test is not found, never another test's numbers.
    if (error && unset(error)) fail(error);
    byId = (data as BacktestRow | null) ?? null;
    if (!byId) return null;
  }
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
  // Supabase returns at most 1,000 rows per request, so read page by page or the newest prices go missing.
  const PAGE = 1000;
  const rows: DailyPrice[] = [];
  for (;;) {
    const { data, error } = await supabase
      .from("daily_prices")
      .select("*")
      .in("ticker", tickers)
      .order("date", { ascending: true })
      .order("ticker")
      .range(rows.length, rows.length + PAGE - 1);
    if (error) throw new Error(error.message);
    rows.push(...data);
    if (data.length < PAGE) return rows;
  }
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

// Today's shares times each past close: your current holdings over time, not the history of the account.
// It starts on the first date every priced holding has a price, so a ticker joining late never looks like a gain.
// A ticker with no price at all is left out. A date where one ticker has no price keeps its last close. `prices` is in date order.
export function buildPortfolioSeries(
  positions: Position[],
  prices: DailyPrice[],
): PortfolioPoint[] {
  const shares = new Map<string, number>();
  for (const p of positions) shares.set(p.ticker, (shares.get(p.ticker) ?? 0) + p.shares);

  const priced = new Set(prices.filter((p) => shares.has(p.ticker)).map((p) => p.ticker));
  const close = new Map<string, number>();
  const byDate = new Map<string, number>();
  for (const price of prices) {
    if (!priced.has(price.ticker)) continue;
    close.set(price.ticker, price.close);
    if (close.size < priced.size) continue;
    byDate.set(price.date, [...close].reduce((sum, [ticker, c]) => sum + shares.get(ticker)! * c, 0));
  }
  return [...byDate].map(([date, value]) => ({ date, value }));
}
