// SAMPLE ROWS, development only. Loaded through lib/queries.ts, which never imports this in a production build.
// The numbers are invented to fill the screens. They are not results of any test.
import type {
  AgentRunRow,
  BacktestRow,
  CurvePoint,
  PaperRow,
  PeriodMetrics,
  UsageRow,
  StrategyRow,
  StrategyVersionRow,
  TradeRow,
} from "@/lib/m1Types";

const USER = "sample-user";
const AT = "2026-12-01T12:00:00Z";

// Made-up weekly chart, the same on every load. It passes through the returns in SEEN and HELD exactly at the split
// (week 353) and at the end (week 518), so the picture agrees with the numbers beside it.
function curve(): CurvePoint[] {
  const start = Date.UTC(2016, 11, 26);
  const at = (i: number, seen: number, held: number, wave: number) => {
    const f = i <= 353 ? i / 353 : (i - 353) / 165;
    const trend = i <= 353 ? (1 + seen) ** f : (1 + seen) * (1 + held) ** f;
    return Math.round(100000 * trend * (1 + Math.sin(Math.PI * f) * wave));
  };
  return Array.from({ length: 519 }, (_, i) => ({
    date: new Date(start + i * 7 * 86400000).toISOString().slice(0, 10),
    strategy: at(i, 0.184, 0.021, 0.035 * Math.sin(i * 0.071) + 0.018 * Math.sin(i * 0.23) + 0.008 * Math.sin(i * 0.9)),
    spy: at(i, 0.129, 0.043, 0.04 * Math.sin(i * 0.052 + 2) + 0.015 * Math.sin(i * 0.19) + 0.007 * Math.sin(i * 0.8)),
  }));
}

const SEEN: PeriodMetrics = { total_return: 0.184, spy_return: 0.129, vs_spy_points: 5.5, max_drawdown: -0.123, trades: 142, win_rate: 0.58, sharpe: 1.12 };
const HELD: PeriodMetrics = { total_return: 0.021, spy_return: 0.043, vs_spy_points: -2.2, max_drawdown: -0.081, trades: 24, win_rate: 0.46, sharpe: 0.31 };

const TRADES: TradeRow[] = Array.from({ length: 30 }, (_, i) => ({
  ticker: ["ACME", "BOLT", "CRUX", "DYNA"][i % 4],
  entry_date: `2024-${String((i % 12) + 1).padStart(2, "0")}-04`,
  exit_date: `2024-${String((i % 12) + 1).padStart(2, "0")}-19`,
  return: ((i * 37) % 21) / 100 - 0.07,
  reason: ["RSI above 55", "Held for 20 trading days", "Down 8% from the buy price"][i % 3],
}));

const WARNINGS = [
  "It made only 24 trades on the held-out dates, so luck could explain much of the result.",
  "Prices are adjusted for splits and dividends, and costs are an estimate.",
];

function test(over: Partial<BacktestRow> & { id: string; strategy_version_id: string }): BacktestRow {
  return {
    user_id: USER, status: "done", error: null,
    start_date: "2016-12-26", split_date: "2023-10-02", end_date: "2026-11-30",
    in_sample: SEEN, held_out: HELD, spy: { total_return: 0.178 }, curve: curve(), trades: TRADES, warnings: WARNINGS,
    created_at: AT, finished_at: AT, ...over,
  };
}

const spec = {
  universe: ["ACME", "BOLT", "CRUX", "DYNA"],
  entry: { all: [{ left: "rsi14", op: "<", right: { value: 30 } }, { left: "close", op: ">", right: { value: 200 } }] },
  exit: { any: [{ left: "rsi14", op: ">", right: { value: 55 } }, { held_days: { value: 20 } }, { stop_pct: { value: 8 } }] },
  sizing: { pct_per_stock: 5, max_positions: 20 },
};
const RULES = "Buy when RSI(14) drops below 30 and the price is above its 200-day average.\nSell when RSI(14) rises above 55, after 20 trading days, or if it falls 8% from the buy price.\nBuy ACME, BOLT, CRUX and DYNA, 5% of the account each, at most 20 at once.";

const ver = (strategy: string, n: number): StrategyVersionRow => ({
  // Earlier versions of the first sample sold at 10%, so "what changed" has something to show.
  id: `${strategy}-v${n}`, strategy_id: strategy, user_id: USER, version: n, spec,
  rules_text: strategy === "sample-a" && n < 3 ? RULES.replace("falls 8%", "falls 10%") : RULES,
  source: n === 1 ? "strategist" : "edit", created_at: AT,
});

const strat = (id: string, name: string): StrategyRow => ({ id, user_id: USER, name, created_at: AT });

export const SAMPLE_STRATEGIES = [strat("sample-a", "Buy the dip in an uptrend"), strat("sample-b", "Test states: running, slow, failed")];

export const SAMPLE_VERSIONS: StrategyVersionRow[] = [
  ver("sample-a", 1), ver("sample-a", 2), ver("sample-a", 3),
  ver("sample-b", 1), ver("sample-b", 2), ver("sample-b", 3), ver("sample-b", 4), ver("sample-b", 5),
];

// A function, so "running" tests are always 5 s and 90 s old when asked for.
const ago = (s: number) => new Date(Date.now() - s * 1000).toISOString();
const none = { in_sample: null, held_out: null, spy: null, curve: null, trades: null, warnings: null, finished_at: null };

export const sampleBacktests = (): BacktestRow[] => [
  test({ id: "t-a1", strategy_version_id: "sample-a-v1", in_sample: { ...SEEN, total_return: -0.023, vs_spy_points: -15.2 }, held_out: { ...HELD, total_return: -0.04, vs_spy_points: -8.3 } }),
  test({ id: "t-a2", strategy_version_id: "sample-a-v2", in_sample: { ...SEEN, total_return: 0.11, vs_spy_points: -1.9 } }),
  test({ id: "t-a3", strategy_version_id: "sample-a-v3" }),
  test({ id: "t-b1", strategy_version_id: "sample-b-v1" }),
  test({ id: "t-b2", strategy_version_id: "sample-b-v2", status: "running", created_at: ago(5), ...none }),
  test({ id: "t-b3", strategy_version_id: "sample-b-v3", status: "running", created_at: ago(90), ...none }),
  test({ id: "t-b4", strategy_version_id: "sample-b-v4", status: "failed", error: "Test failed, try again", ...none }),
  // sample-b v5 has no test at all.
];

export const SAMPLE_USAGE: UsageRow = {
  ideas: { used: 3, limit: 10 },
  backtests: { used: 12, limit: 50 },
  saved: { used: 5, limit: 25 },
  paper: { used: 1, limit: 3 },
  idea_chars: 1000,
};

export const SAMPLE_PAPER: PaperRow[] = [
  {
    id: "sample-paused", strategy_id: "sample-a", name: "52-week high breakout", state: "paused_loss",
    value: "$81,190", high: "$102,000", loss: "−$20,810 (−20.4%)", paused_on: "12 Dec", spy_since: "+3.1%",
    positions: [
      { ticker: "BOLT", shares: 60, value: "$6,120", change: "▼ −18.0%" },
      { ticker: "DYNA", shares: 140, value: "$7,010", change: "▼ −9.4%" },
    ],
    orders: [],
  },
  {
    id: "sample-waiting", strategy_id: "sample-a", name: "Buy the dip in an uptrend", state: "waiting_price",
    value: "$100,000", high: "$100,000", loss: "", paused_on: "", spy_since: "",
    positions: [],
    orders: [
      {
        title: "Buy 41 CRUX", detail: "", price: "", status: "waiting",
        why: "After Thursday 12 Dec’s close, RSI(14) was below 30 and the price was above its 200-day average.",
        why_waiting: "It should fill at Friday’s opening price, which hasn’t reached us yet. We never fill at a guessed price. We’ll try again after the next trading day.",
      },
      { title: "Sold 30 ACME", detail: "Fri 13 Dec · held 20 days", price: "$52.18", status: "filled" },
      { title: "Bought 18 BOLT", detail: "Wed 11 Dec · RSI below 30", price: "$110.40", status: "filled" },
    ],
  },
];

const run = (id: string, over: Partial<AgentRunRow>): AgentRunRow => ({
  id, user_id: USER, kind: "idea", status: "running", idea: "Buy big stocks when they drop hard but are still in an uptrend.",
  answers: null, questions: null, error: null, strategy_version_id: null, tries: 1, cost_cents: 2, created_at: ago(20), ...over,
});

export const sampleRuns = (): AgentRunRow[] => [
  run("sample-working", { step: 2 }),
  // The first question has choices (radio buttons); the second has none (text box).
  run("sample-questions", {
    status: "needs_answer",
    questions: ["How big a drop counts as “hard”?", "Which stocks should it trade?"],
    options: [["Down 10% or more in 5 days", "RSI(14) below 30, a common “oversold” sign"], []],
  }),
  run("sample-rules", { status: "done", strategy_version_id: "sample-a-v3" }),
  run("sample-unsupported", { status: "done", idea: "Buy ACME when the news about it turns positive and sell a week later.", unsupported: { missing: "News signals. For now, rules can only use daily prices and trading volume.", closest_rules: "Buy ACME when the price closes higher 3 days in a row.\nSell after holding for 5 trading days." } }),
  run("sample-failed", { status: "failed", tries: 3, error: "The idea needs more than 6 conditions. Strategies can have at most 6." }),
];
