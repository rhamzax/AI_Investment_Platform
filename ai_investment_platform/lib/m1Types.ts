// Row types for the M1 tables (docs/design/M1-4.md section 1). Dates are ISO strings.
// Shapes of the jsonb columns are ASSUMED until the backtester (task B) and the
// Strategist (task F) are built: check them against the real rows. Returns are fractions (0.184 = 18.4%).

export type StrategyRow = {
  id: string;
  user_id: string;
  name: string;
  created_at: string;
};

export type StrategyVersionRow = {
  id: string;
  strategy_id: string;
  user_id: string;
  version: number;
  spec: Record<string, unknown>;
  rules_text: string;
  source: "strategist" | "edit" | "change";
  created_at: string;
};

// One period (in_sample or held_out), as the backtester wrote it.
export type PeriodMetrics = {
  total_return: number;
  spy_return: number;
  // Strategy return minus SPY return, in percentage points, worked out by the backtester. ASSUMED column name.
  // The app never subtracts the two returns itself.
  vs_spy_points?: number;
  max_drawdown: number; // zero or negative
  trades: number;
  win_rate: number | null; // 0 to 1. Null when there were no trades. Shown as "–", never 0.
  sharpe: number | null; // Null when it can't be worked out. Shown as "–", never 0.
};

// All normalised to 100,000. qqq is missing on tests run before QQQ was added.
export type CurvePoint = { date: string; strategy: number; spy: number; qqq?: number | null };

// One row of the comparison table, as the backtester wrote it. start and end are dollars, the rest fractions.
export type ComparisonRow = {
  name: "Strategy" | "SPY" | "QQQ";
  start: number;
  end: number;
  return: number;
  cagr: number | null; // null under a year
  max_drawdown: number; // zero or negative
};

export type TradeRow = {
  ticker: string;
  entry_date: string;
  exit_date: string | null; // null: still held at the end of the test, return is up to the last close
  return: number;
  reason: string;
};

export type BacktestRow = {
  id: string;
  user_id: string;
  strategy_version_id: string;
  status: "running" | "done" | "failed";
  error: string | null;
  // Null while the test is running or after it failed.
  start_date: string | null;
  split_date: string | null;
  end_date: string | null;
  in_sample: PeriodMetrics | null;
  held_out: PeriodMetrics | null;
  spy: { total_return: number; comparison?: ComparisonRow[] } | null;
  curve: CurvePoint[] | null;
  trades: TradeRow[] | null;
  warnings: string[] | null;
  created_at: string;
  finished_at: string | null;
};

export type AgentRunRow = {
  id: string;
  user_id: string;
  kind: "idea" | "change";
  status: "running" | "needs_answer" | "done" | "failed";
  idea: string;
  answers: string[] | null;
  questions: string[] | null;
  error: string | null;
  strategy_version_id: string | null;
  tries: number;
  // Which working step the Strategist is on. Null until it says. Without it no step is shown as done.
  step?: "reading" | "stocks" | "rules" | "checking" | null;
  cost_cents: number;
  created_at: string;
  // NOT in M1-4: how an "idea not supported" outcome is stored is undecided. Assumed here.
  // `closest_rules` is the nearest rules text the app can build, when there is one.
  unsupported?: { missing: string; closest_rules?: string | null } | null;
  // NOT in M1-4: answer choices, one list per question (same order as `questions`). An empty or missing list means a text box.
  options?: string[][] | null;
}

// Counts from the `usage` and `strategies` tables, with the limits from M1-4.
export type UsageRow = {
  ideas: { used: number; limit: number };
  backtests: { used: number; limit: number };
  saved: { used: number; limit: number };
  idea_chars: number;
};

// What the pages need, joined from the rows above.
export type StrategySummary = {
  strategy: StrategyRow;
  versions: number;
  changed: string; // when the latest version was saved
  latest: { version: number; backtest: BacktestRow | null };
};

export type StrategyDetail = {
  strategy: StrategyRow;
  versions: { version: StrategyVersionRow; backtest: BacktestRow | null }[]; // newest first
};

export type ResultData = {
  strategy: StrategyRow;
  version: StrategyVersionRow;
  versionCount: number;
  backtest: BacktestRow | null;
};
