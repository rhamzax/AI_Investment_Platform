begin;
-- M1-23: the day-by-day record behind one backtest. Only the backend reads it.
create table if not exists backtest_details (
    backtest_id uuid primary key references backtests (id) on delete cascade,
    user_id uuid not null references auth.users (id) on delete cascade,
    format int not null default 1,          -- bump when the record shape changes
    days jsonb not null,                    -- {dates, value, spy, cash, held, fills, decisions}
    tickers jsonb not null,                 -- {"AAPL": {close, values: {"rsi(14)": [...]}, mask: [...]}}
    workings jsonb not null,                -- how each headline number was worked out, per period
    created_at timestamptz not null default now()
);
create index if not exists backtest_details_user_created_idx on backtest_details (user_id, created_at desc);
alter table backtest_details enable row level security;
-- No policy: it holds raw daily prices (SPEC 7), so only the secret key can reach it.
revoke all on backtest_details from anon, authenticated;
commit;
