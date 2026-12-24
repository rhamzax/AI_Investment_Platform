// Response shapes from docs/design/M2-1.md. Money is a string such as "50000.00". Percent fields are percent numbers (1.25 = 1.25%).
type Money = string;
type Pct = number | string;

export type Order = {
  id: string;
  ticker: string;
  side: "buy" | "sell";
  type: "market" | "limit";
  shares: string | null;
  dollars: Money | null;
  limit_price: Money | null;
  status: "waiting" | "filled" | "cancelled" | "rejected";
  reason: string | null;
  client_id: string;
  placed_at: string;
  filled_on: string | null;
  fill_shares: string | null;
  fill_price: Money | null;
  company_name: string;
  estimated_value: Money | null;
  price_time?: string | null; // UTC; only when POST /paper/orders filled it from the latest price
};

export type PaperHolding = {
  ticker: string;
  company_name: string;
  shares: string;
  average_cost: Money;
  price: Money | null;
  value: Money | null;
  day_change: Money | null;
  day_change_pct: Pct | null;
  total_return: Money | null;
  total_return_pct: Pct | null;
};

export type PaperAccount = {
  starting_cash: Money;
  cash: Money;
  available_cash: Money;
  holdings_value: Money;
  total_value: Money;
  day_change: Money;
  day_change_pct: Pct;
  total_return: Money;
  total_return_pct: Pct;
  as_of: string | null;
  holdings: PaperHolding[];
  waiting: Order[];
};

export type AccountHistory = { points: { date: string; value: Money; spy: Money }[] };

export type StockDetail = {
  ticker: string;
  company_name: string;
  exchange: string | null;
  kind: "stock" | "etf";
  price: Money;
  price_time: string | null; // UTC time of the latest price, or null when price is the last close
  market_open: boolean;
  as_of: string;
  day_change: Money;
  day_change_pct: Pct;
  open: Money | null;
  high: Money | null;
  low: Money | null;
  volume: number | null;
  high_52w: Money | null;
  low_52w: Money | null;
  market_cap: string | null;
  pe_ratio: string | null;
  dividend_yield: string | null;
  about: string | null;
};

export type StockChart = {
  range: Range;
  points: { date: string; close: Money }[];
  change: Money;
  change_pct: Pct;
};

// For 1D, `date` is a UTC time (one point a minute); for the others it is a date.
export const RANGES = ["1D", "1W", "1M", "3M", "1Y", "5Y"] as const;
export type Range = (typeof RANGES)[number];

export type ExploreStock = { ticker: string; company_name: string; price: Money; day_change_pct: Pct; spark: number[] };
export type Explore = {
  movers_up: ExploreStock[];
  movers_down: ExploreStock[];
  groups: { id: string; title: string; stocks: ExploreStock[] }[];
};

export type SearchMatch = { ticker: string; company_name: string; exchange: string | null };
