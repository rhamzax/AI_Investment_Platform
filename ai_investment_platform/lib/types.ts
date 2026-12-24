export type Position = {
  id: string;
  ticker: string;
  shares: number;
  cost_basis: number;
  opened_at: string;
  created_at: string;
  updated_at: string;
};

export type DailyPrice = {
  id: string;
  ticker: string;
  date: string;
  close: number;
  created_at: string;
};
