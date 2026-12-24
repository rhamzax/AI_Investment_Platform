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
  win_rate: number; // 0 to 1
  sharpe: number;
};

export type CurvePoint = { date: string; strategy: number; spy: number }; // both normalised to 100,000

export type TradeRow = {
  ticker: string;
  entry_date: string;
  exit_date: string;
  return: number;
  reason: string;
};

export type BacktestRow = {
  id: string;
  user_id: string;
  strategy_version_id: string;
  status: "running" | "done" | "failed";
  error: string | null;
  start_date: string;
  split_date: string;
  end_date: string;
  in_sample: PeriodMetrics | null;
  held_out: PeriodMetrics | null;
  spy: { total_return: number } | null;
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
  step?: 1 | 2 | 3 | 4; // NOT in M1-4: which working step the Strategist is on. Assumed; without it no steps are shown.
  cost_cents: number;
  created_at: string;
  // NOT in M1-4: how an "idea not supported" outcome is stored is undecided. Assumed here.
  // `closest_rules` is the nearest rules text the app can build, when there is one.
  unsupported?: { missing: string; closest_rules?: string | null } | null;
  // NOT in M1-4: answer choices, one list per question (same order as `questions`). An empty or missing list means a text box.
  options?: string[][] | null;
}

// Sample-only shapes for the pages whose tables do not exist yet. Every number is stored, never worked out here.
export type UsageRow = {
  ideas: { used: number; limit: number };
  backtests: { used: number; limit: number };
  saved: { used: number; limit: number };
  paper: { used: number; limit: number };
  idea_chars: number;
};

export type PaperRow = {
  id: string;
  strategy_id: string;
  name: string;
  state: "paused_loss" | "waiting_price";
  value: string; // already formatted, e.g. "$81,190"
  high: string;
  loss: string; // "−$20,810 (−20.4%)"
  paused_on: string;
  spy_since: string;
  positions: { ticker: string; shares: number; value: string; change: string }[];
  orders: { title: string; detail: string; price: string; status: "waiting" | "filled"; why?: string; why_waiting?: string }[];
};;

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
