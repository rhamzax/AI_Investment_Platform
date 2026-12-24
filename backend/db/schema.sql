-- AI Investment Research Platform — Supabase schema
-- Run in the Supabase SQL editor (or via `supabase db push`) against a fresh project.
-- RLS is on everywhere: users read only their own rows, writes go through FastAPI.

create extension if not exists "pgcrypto";

-- ---------------------------------------------------------------------------
-- tickers: parent table — single source of truth for what a valid ticker is.
-- Every other table FKs into this instead of storing free-text ticker
-- strings, so a typo can't silently create orphaned/inconsistent rows.
-- Ingestion/agent code should upsert here before writing to the tables below.
-- ---------------------------------------------------------------------------
create table if not exists tickers (
    ticker text primary key,
    company_name text not null,
    sector text,
    created_at timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- positions: manually-entered portfolio holdings, shown in the dashboard
-- ---------------------------------------------------------------------------
create table if not exists positions (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users (id) on delete cascade,
    ticker text not null references tickers (ticker),
    shares numeric not null,
    cost_basis numeric not null,
    opened_at date not null default current_date,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists positions_ticker_idx on positions (ticker);
create index if not exists positions_user_id_idx on positions (user_id);

-- ---------------------------------------------------------------------------
-- raw_data_cache: normalized responses from each ingestion source, keyed by
-- ticker + source, so agents and re-runs don't re-hit rate-limited APIs.
-- One row per fetch — multiple rows accumulate per ticker/source over time.
-- ---------------------------------------------------------------------------
create table if not exists raw_data_cache (
    id uuid primary key default gen_random_uuid(),
    ticker text not null references tickers (ticker),
    source text not null check (
        source in ('sec_edgar', 'fred', 'yfinance', 'finnhub', 'alpha_vantage')
    ),
    data jsonb not null,
    fetched_at timestamptz not null default now()
);

create index if not exists raw_data_cache_ticker_source_idx
    on raw_data_cache (ticker, source, fetched_at desc);

-- ---------------------------------------------------------------------------
-- theses: intermediate output from the Bull and Bear agents for a given run.
-- One row per stance, tied together by run_id — a single run produces two
-- rows here (one bull, one bear).
-- ---------------------------------------------------------------------------
create table if not exists theses (
    id uuid primary key default gen_random_uuid(),
    ticker text not null references tickers (ticker),
    run_id uuid not null default gen_random_uuid(),
    stance text not null check (stance in ('bull', 'bear')),
    thesis text not null,
    key_points jsonb,
    sources jsonb, -- which raw_data_cache rows/sources were used
    created_at timestamptz not null default now()
);

create index if not exists theses_run_id_idx on theses (run_id);
create index if not exists theses_ticker_idx on theses (ticker);

-- ---------------------------------------------------------------------------
-- memos: final Judge Agent output — what the dashboard's memo view renders
-- ---------------------------------------------------------------------------
create table if not exists memos (
    id uuid primary key default gen_random_uuid(),
    ticker text not null references tickers (ticker),
    run_id uuid not null,
    verdict text not null check (verdict in ('bullish', 'bearish', 'neutral')),
    confidence numeric check (confidence >= 0 and confidence <= 1),
    summary text not null,
    bull_thesis_id uuid references theses (id),
    bear_thesis_id uuid references theses (id),
    created_at timestamptz not null default now()
);

create index if not exists memos_ticker_idx on memos (ticker);
create index if not exists memos_run_id_idx on memos (run_id);

-- ---------------------------------------------------------------------------
-- daily_prices: end-of-day close per ticker, used to chart portfolio value
-- over time and compute current market value vs. cost basis. One row per
-- ticker/date — populated by POST /prices/sync (ingestion/daily_price.py),
-- not by the agent pipeline.
-- ---------------------------------------------------------------------------
create table if not exists daily_prices (
    id uuid primary key default gen_random_uuid(),
    ticker text not null references tickers (ticker),
    date date not null,
    close numeric not null,
    created_at timestamptz not null default now(),
    unique (ticker, date)
);

create index if not exists daily_prices_ticker_date_idx
    on daily_prices (ticker, date desc);

-- ---------------------------------------------------------------------------
-- updated_at trigger for positions
-- ---------------------------------------------------------------------------
create or replace function set_updated_at()
returns trigger
language plpgsql
as $$
begin
    new.updated_at = now();
    return new;
end;
$$;

drop trigger if exists positions_set_updated_at on positions;
create trigger positions_set_updated_at
    before update on positions
    for each row
    execute function set_updated_at();

-- ---------------------------------------------------------------------------
-- Row Level Security (same end state as migrations/001_m0_auth.sql).
-- Reads only through the publishable key; every write goes through FastAPI with the secret key.
-- ---------------------------------------------------------------------------
alter table tickers enable row level security;
alter table positions enable row level security;
alter table raw_data_cache enable row level security;
alter table theses enable row level security;
alter table memos enable row level security;
alter table daily_prices enable row level security;

drop function if exists public.is_owner();  -- nobody is an owner

drop policy if exists "read own - positions" on positions;
create policy "read own - positions" on positions for select to authenticated
  using (user_id = (select auth.uid()));
drop policy if exists "read - tickers" on tickers;
create policy "read - tickers" on tickers for select to authenticated using (true);
drop policy if exists "owner read - theses" on theses;
drop policy if exists "owner read - memos" on memos;
-- theses, memos and raw_data_cache: no policy, so only the secret key (the backend) can reach them.
-- Raw prices: any signed-in user, so Holdings values are right.
drop policy if exists "allow all - daily_prices" on daily_prices;
drop policy if exists "owner read - daily_prices" on daily_prices;
drop policy if exists "read - daily_prices" on daily_prices;
create policy "read - daily_prices" on daily_prices for select to authenticated using (true);

revoke all on tickers, positions, raw_data_cache, theses, memos, daily_prices from anon;
revoke insert, update, delete, truncate on tickers, positions, raw_data_cache, theses, memos, daily_prices from authenticated;
revoke all on raw_data_cache, theses, memos from authenticated;

-- ---------------------------------------------------------------------------
-- Realtime — dashboard subscribes to memos so new verdicts appear live
-- ---------------------------------------------------------------------------
do $$ begin
    if not exists (select 1 from pg_publication_tables
                   where pubname = 'supabase_realtime' and tablename = 'memos') then
        alter publication supabase_realtime add table memos;
    end if;
end $$;

-- ===========================================================================
-- M1-4 (same end state as migrations/002_m1_strategies.sql)
-- ===========================================================================
create table if not exists strategies (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users (id) on delete cascade,
    name text not null check (char_length(name) between 1 and 80),
    created_at timestamptz not null default now()
);
create index if not exists strategies_user_created_idx on strategies (user_id, created_at desc);

create table if not exists strategy_versions (
    id uuid primary key default gen_random_uuid(),
    strategy_id uuid not null references strategies (id) on delete cascade,
    user_id uuid not null references auth.users (id) on delete cascade,
    version int not null check (version >= 1),
    spec jsonb not null,
    rules_text text not null,
    source text not null check (source in ('strategist', 'edit', 'change', 'improve')),
    created_at timestamptz not null default now(),
    unique (strategy_id, version)
);

-- A saved version never changes, even for the secret key. Rows go only by cascade.
create or replace function public.strategy_versions_no_update() returns trigger
language plpgsql set search_path = public as $$
begin
    raise exception 'strategy_versions rows cannot be changed';
end;
$$;
drop trigger if exists strategy_versions_no_update on strategy_versions;
create trigger strategy_versions_no_update before update on strategy_versions
    for each row execute function public.strategy_versions_no_update();

-- Dates and results are filled in when the test finishes, so they are null while it runs.
create table if not exists backtests (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users (id) on delete cascade,
    strategy_version_id uuid not null references strategy_versions (id) on delete cascade,
    status text not null check (status in ('running', 'done', 'failed')),
    error text,
    start_date date,
    split_date date,
    end_date date,
    in_sample jsonb,
    held_out jsonb,
    spy jsonb,
    curve jsonb,
    trades jsonb,
    warnings jsonb,
    created_at timestamptz not null default now(),
    finished_at timestamptz
);
create unique index if not exists backtests_one_running_idx on backtests (user_id) where status = 'running';
create index if not exists backtests_user_created_idx on backtests (user_id, created_at desc);
create index if not exists backtests_version_idx on backtests (strategy_version_id);

-- strategy_id and base_version are not in M1-4: a change run that waits for answers must remember what it changes.
create table if not exists agent_runs (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users (id) on delete cascade,
    kind text not null check (kind in ('idea', 'change')),
    status text not null check (status in ('running', 'needs_answer', 'done', 'failed')),
    idea text not null check (char_length(idea) between 1 and 1000),
    answers jsonb,
    questions jsonb,
    error text,
    strategy_version_id uuid references strategy_versions (id) on delete set null,
    strategy_id uuid references strategies (id) on delete cascade,
    base_version int,
    tries int not null default 0,
    cost_cents numeric not null default 0,
    step text check (step in ('reading', 'stocks', 'rules', 'checking')),
    created_at timestamptz not null default now()
);
alter table agent_runs add column if not exists step text check (step in ('reading', 'stocks', 'rules', 'checking'));
create unique index if not exists agent_runs_one_running_idx on agent_runs (user_id) where status = 'running';
create index if not exists agent_runs_user_created_idx on agent_runs (user_id, created_at desc);

create table if not exists usage (
    user_id uuid not null references auth.users (id) on delete cascade,
    day date not null,
    kind text not null check (kind in ('strategist', 'backtest', 'improve')),
    n int not null default 0 check (n >= 0),
    primary key (user_id, day, kind)
);

-- Global, not user data.
create table if not exists spend_daily (
    day date primary key,
    cents numeric not null default 0 check (cents >= 0)
);

-- Shared price cache: no user_id, nobody reads it through the publishable key.
create table if not exists prices_daily (
    ticker text not null,
    date date not null,
    open numeric not null,
    high numeric not null,
    low numeric not null,
    close numeric not null,
    volume bigint not null,
    source text not null,
    fetched_on date not null,
    primary key (ticker, date)
);

-- Limits. take_quota raises the counter only while it is under p_limit, in one statement, so parallel
-- calls cannot pass it. p_kind null means spend only (a further model call in a run that is already counted).
create or replace function public.take_quota(p_user uuid, p_kind text, p_limit int, p_cents numeric)
returns text language plpgsql set search_path = public as $$
declare
    d date := (now() at time zone 'utc')::date;
    got int;
begin
    if p_kind is not null and p_kind not in ('strategist', 'backtest', 'improve') then raise exception 'bad kind'; end if;
    if p_cents < 0 then raise exception 'bad cents'; end if;
    if p_cents > 500 then return 'spend_limit'; end if;
    if p_kind is not null then
        if p_limit < 1 then return 'user_limit'; end if;
        insert into usage (user_id, day, kind, n) values (p_user, d, p_kind, 1)
            on conflict (user_id, day, kind) do update set n = usage.n + 1 where usage.n < p_limit;
        get diagnostics got = row_count;
        if got = 0 then return 'user_limit'; end if;
    end if;
    if p_cents > 0 then
        insert into spend_daily (day, cents) values (d, p_cents)
            on conflict (day) do update set cents = spend_daily.cents + p_cents
            where spend_daily.cents + p_cents <= 500;
        get diagnostics got = row_count;
        if got = 0 then
            if p_kind is not null then
                update usage set n = n - 1 where user_id = p_user and day = d and kind = p_kind and n > 0;
            end if;
            return 'spend_limit';
        end if;
    end if;
    return 'ok';
end;
$$;

-- p_kind null refunds spend only, p_cents 0 refunds the count only.
create or replace function public.refund_quota(p_user uuid, p_kind text, p_cents numeric)
returns void language plpgsql set search_path = public as $$
declare d date := (now() at time zone 'utc')::date;
begin
    if p_kind is not null then
        update usage set n = n - 1 where user_id = p_user and day = d and kind = p_kind and n > 0;
    end if;
    if p_cents > 0 then
        update spend_daily set cents = greatest(cents - p_cents, 0) where day = d;
    end if;
end;
$$;

-- A call that cost more than its reservation: the extra is added even past the cap, so the real spend is counted.
create or replace function public.charge_quota(p_cents numeric)
returns void language plpgsql set search_path = public as $$
declare d date := (now() at time zone 'utc')::date;
begin
    if p_cents < 0 then raise exception 'bad cents'; end if;
    if p_cents > 0 then
        insert into spend_daily (day, cents) values (d, p_cents)
            on conflict (day) do update set cents = spend_daily.cents + p_cents;
    end if;
end;
$$;

revoke execute on function public.take_quota(uuid, text, int, numeric) from public, anon, authenticated;
revoke execute on function public.refund_quota(uuid, text, numeric) from public, anon, authenticated;
revoke execute on function public.charge_quota(numeric) from public, anon, authenticated;
grant execute on function public.take_quota(uuid, text, int, numeric) to service_role;
grant execute on function public.refund_quota(uuid, text, numeric) to service_role;
grant execute on function public.charge_quota(numeric) to service_role;

alter table strategies enable row level security;
alter table strategy_versions enable row level security;
alter table backtests enable row level security;
alter table agent_runs enable row level security;
alter table usage enable row level security;
alter table spend_daily enable row level security;
alter table prices_daily enable row level security;

drop policy if exists "read own - strategies" on strategies;
create policy "read own - strategies" on strategies for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists "read own - strategy_versions" on strategy_versions;
create policy "read own - strategy_versions" on strategy_versions for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists "read own - backtests" on backtests;
create policy "read own - backtests" on backtests for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists "read own - agent_runs" on agent_runs;
create policy "read own - agent_runs" on agent_runs for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists "read own - usage" on usage;
create policy "read own - usage" on usage for select to authenticated using (user_id = (select auth.uid()));
-- spend_daily and prices_daily: no policy, so only the secret key can reach them.

revoke all on strategies, strategy_versions, backtests, agent_runs, usage, spend_daily, prices_daily from anon;
revoke insert, update, delete, truncate on strategies, strategy_versions, backtests, agent_runs, usage from authenticated;
revoke all on spend_daily, prices_daily from authenticated;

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

-- ===========================================================================
-- M2-1: practice brokerage (same end state as migrations/004_m2_paper.sql, docs/design/M2-1.md).
-- Cash and holdings are always worked out from filled orders, never stored twice.
-- Only the backend writes: users may read their own rows.
-- ===========================================================================
create table if not exists paper_accounts (
    user_id uuid primary key references auth.users (id) on delete cascade,
    starting_cash numeric not null default 50000 check (starting_cash >= 0),
    created_at timestamptz not null default now()
);

create table if not exists paper_orders (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users (id) on delete cascade,
    ticker text not null check (ticker ~ '^[A-Z0-9.\-]{1,10}$'),
    side text not null check (side in ('buy', 'sell')),
    type text not null check (type in ('market', 'limit')),
    shares numeric(18, 4) check (shares > 0),
    dollars numeric(18, 2) check (dollars > 0),
    limit_price numeric(18, 4) check (limit_price > 0),
    status text not null default 'waiting' check (status in ('waiting', 'filled', 'cancelled', 'rejected')),
    reason text,
    client_id uuid not null,
    placed_at timestamptz not null default now(),
    filled_on date,
    fill_shares numeric(18, 4) check (fill_shares > 0),
    fill_price numeric(18, 4) check (fill_price > 0),
    unique (user_id, client_id),                       -- a double tap places one order
    constraint paper_orders_one_amount check ((shares is null) <> (dollars is null)),
    constraint paper_orders_limit_only check ((type = 'limit') = (limit_price is not null)),
    constraint paper_orders_fill_fields check (
        (status = 'filled') = (filled_on is not null and fill_shares is not null and fill_price is not null))
);
create index if not exists paper_orders_user_placed_idx on paper_orders (user_id, placed_at desc);
create index if not exists paper_orders_user_status_idx on paper_orders (user_id, status);

-- Cash from filled orders. Each fill is rounded to cents, the same as paper/rules.py.
create or replace function public.paper_cash(p_user uuid) returns numeric
language sql stable set search_path = public as $$
    select a.starting_cash + coalesce((
        select sum(case o.side when 'sell' then 1 else -1 end * round(o.fill_shares * o.fill_price, 2))
        from paper_orders o where o.user_id = p_user and o.status = 'filled'), 0)
    from paper_accounts a where a.user_id = p_user
$$;

create or replace function public.paper_held(p_user uuid, p_ticker text) returns numeric
language sql stable set search_path = public as $$
    select coalesce(sum(case side when 'buy' then fill_shares else -fill_shares end), 0)
    from paper_orders where user_id = p_user and ticker = p_ticker and status = 'filled'
$$;

-- Places one order. The account row is locked first, so two tabs placing at once run one after the other and
-- the second sees the first one's reserved cash or shares. The same client_id again returns the first order.
-- p_need: dollars this buy would set aside. p_sell_shares: shares this sell asks for. p_prices: last closes by ticker,
-- used to value waiting market orders. Errors start with "paper:" and are shown to the user as written.
create or replace function public.paper_place_order(
    p_user uuid, p_order jsonb, p_prices jsonb, p_buy_slip numeric, p_need numeric, p_sell_shares numeric)
returns jsonb language plpgsql set search_path = public as $$
declare
    o paper_orders;
    t text := p_order->>'ticker';
    reserved numeric;
    avail numeric;
begin
    perform 1 from paper_accounts where user_id = p_user for update;
    if not found then raise exception 'paper: No practice account.'; end if;
    select * into o from paper_orders where user_id = p_user and client_id = (p_order->>'client_id')::uuid;
    if found then return to_jsonb(o); end if;
    if p_order->>'side' = 'buy' then
        select coalesce(sum(case
            when dollars is not null then dollars
            when type = 'limit' then shares * limit_price
            else shares * coalesce((p_prices->>ticker)::numeric, 0) * p_buy_slip end), 0)
          into reserved from paper_orders where user_id = p_user and status = 'waiting' and side = 'buy';
        avail := paper_cash(p_user) - reserved;
        if p_need > avail then
            raise exception 'paper: You have $% available.', to_char(greatest(avail, 0), 'FM999,999,999,990.00');
        end if;
    else
        select coalesce(sum(case when shares is not null then shares
            else trunc(dollars / nullif((p_prices->>ticker)::numeric, 0), 4) end), 0)
          into reserved from paper_orders where user_id = p_user and status = 'waiting' and side = 'sell' and ticker = t;
        avail := paper_held(p_user, t) - reserved;
        if p_sell_shares > avail then
            raise exception 'paper: You can sell up to % shares of %.', rtrim(rtrim(to_char(greatest(avail, 0), 'FM999999990.0000'), '0'), '.'), t;
        end if;
    end if;
    insert into paper_orders (user_id, ticker, side, type, shares, dollars, limit_price, client_id, placed_at)
    values (p_user, t, p_order->>'side', p_order->>'type', (p_order->>'shares')::numeric, (p_order->>'dollars')::numeric,
            (p_order->>'limit_price')::numeric, (p_order->>'client_id')::uuid, (p_order->>'placed_at')::timestamptz)
    returning * into o;
    return to_jsonb(o);
end;
$$;

-- Fills one waiting order. Locks the account row, then updates only a row that is still waiting, so a second
-- call (another tab, a retry) changes nothing. Cash and shares are checked again inside the lock.
-- Returns 'filled', 'rejected' or 'skipped' (it was no longer waiting).
create or replace function public.paper_fill_order(
    p_user uuid, p_order uuid, p_shares numeric, p_price numeric, p_day date)
returns text language plpgsql set search_path = public as $$
declare
    o paper_orders;
    why text;
begin
    perform 1 from paper_accounts where user_id = p_user for update;
    select * into o from paper_orders where id = p_order and user_id = p_user and status = 'waiting' for update;
    if not found then return 'skipped'; end if;
    if p_shares <= 0 or p_price <= 0 then
        why := 'Nothing to fill at that price.';
    elsif o.side = 'buy' and round(p_shares * p_price, 2) > paper_cash(p_user) then
        why := 'Not enough cash when it filled.';
    elsif o.side = 'sell' and p_shares > paper_held(p_user, o.ticker) then
        why := 'Not enough shares when it filled.';
    end if;
    if why is not null then
        update paper_orders set status = 'rejected', reason = why where id = o.id and user_id = p_user and status = 'waiting';
        return 'rejected';
    end if;
    update paper_orders set status = 'filled', filled_on = p_day, fill_shares = p_shares, fill_price = p_price
        where id = o.id and user_id = p_user and status = 'waiting';
    return 'filled';
end;
$$;

revoke execute on function public.paper_cash(uuid) from public, anon, authenticated;
revoke execute on function public.paper_held(uuid, text) from public, anon, authenticated;
revoke execute on function public.paper_place_order(uuid, jsonb, jsonb, numeric, numeric, numeric) from public, anon, authenticated;
revoke execute on function public.paper_fill_order(uuid, uuid, numeric, numeric, date) from public, anon, authenticated;
grant execute on function public.paper_cash(uuid) to service_role;
grant execute on function public.paper_held(uuid, text) to service_role;
grant execute on function public.paper_place_order(uuid, jsonb, jsonb, numeric, numeric, numeric) to service_role;
grant execute on function public.paper_fill_order(uuid, uuid, numeric, numeric, date) to service_role;

alter table paper_accounts enable row level security;
alter table paper_orders enable row level security;
create policy "read own - paper_accounts" on paper_accounts for select to authenticated using (user_id = (select auth.uid()));
create policy "read own - paper_orders" on paper_orders for select to authenticated using (user_id = (select auth.uid()));
-- No insert, update or delete policy: only FastAPI writes.
revoke all on paper_accounts, paper_orders from anon;
revoke insert, update, delete, truncate on paper_accounts, paper_orders from authenticated;

-- ===========================================================================
-- M1-28 (same end state as migrations/005_m1_28_improve.sql)
-- ===========================================================================
-- "Keep improving": the user's switch for one strategy. It outlives any one run: each day's work is an
-- improve_runs row with keep_id set. A restart fails the running row, never this one, and the next start
-- picks the switch up again (enabled, resume_at passed, no running run).
create table if not exists improve_keep (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users (id) on delete cascade,
    strategy_id uuid not null references strategies (id) on delete cascade,
    base_version_id uuid not null references strategy_versions (id) on delete cascade,
    enabled boolean not null default true,
    stop_reason text check (stop_reason in ('user', 'no_gain', 'error')),
    max_empty_runs int not null default 3 check (max_empty_runs between 1 and 10),
    resume_at timestamptz not null default now(),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint improve_keep_reason_when_off check (enabled = (stop_reason is null))
);
create unique index if not exists improve_keep_one_on_idx on improve_keep (user_id) where enabled;
create index if not exists improve_keep_user_idx on improve_keep (user_id, created_at desc);

create table if not exists improve_runs (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users (id) on delete cascade,
    strategy_id uuid not null references strategies (id) on delete cascade,
    base_version_id uuid not null references strategy_versions (id) on delete cascade,
    keep_id uuid references improve_keep (id) on delete cascade,
    status text not null check (status in ('running', 'done', 'failed', 'stopped')),
    stop_reason text check (stop_reason in ('rounds', 'no_gain', 'time', 'cost', 'day_limit', 'user', 'error')),
    stop_requested boolean not null default false,
    error text,
    end_date date not null,
    b_start date not null,
    c_start date not null,
    max_rounds int not null check (max_rounds between 1 and 8),
    cost_cap_cents numeric not null check (cost_cap_cents >= 0),
    cost_cents numeric not null default 0 check (cost_cents >= 0),
    best_round int,
    held_out jsonb,
    held_out_uses int,
    tried_total int,
    decision text check (decision in ('accepted', 'rejected')),
    new_version_id uuid references strategy_versions (id) on delete set null,
    created_at timestamptz not null default now(),
    beat_at timestamptz not null default now(),
    finished_at timestamptz,
    constraint improve_runs_keep_no_accept check (keep_id is null or (decision is null and new_version_id is null))
);
create unique index if not exists improve_runs_one_running_idx on improve_runs (user_id) where status = 'running';
create index if not exists improve_runs_user_created_idx on improve_runs (user_id, created_at desc);
create index if not exists improve_runs_keep_idx on improve_runs (keep_id, created_at desc) where keep_id is not null;

create table if not exists improve_rounds (
    id uuid primary key default gen_random_uuid(),
    run_id uuid not null references improve_runs (id) on delete cascade,
    user_id uuid not null references auth.users (id) on delete cascade,
    n int not null check (n >= 1),
    status text not null check (status in ('kept', 'rejected')),
    reason_code text not null,
    change_text text,
    agent_reason text check (char_length(agent_reason) <= 300),
    spec jsonb,
    before jsonb,
    after jsonb,
    spy jsonb,
    neighbours jsonb,
    cost_cents numeric not null default 0 check (cost_cents >= 0),
    created_at timestamptz not null default now(),
    unique (run_id, n)
);

alter table improve_keep enable row level security;
alter table improve_runs enable row level security;
alter table improve_rounds enable row level security;
create policy "read own - improve_keep" on improve_keep for select to authenticated using (user_id = (select auth.uid()));
create policy "read own - improve_runs" on improve_runs for select to authenticated using (user_id = (select auth.uid()));
create policy "read own - improve_rounds" on improve_rounds for select to authenticated using (user_id = (select auth.uid()));
revoke all on improve_keep, improve_runs, improve_rounds from anon;
revoke insert, update, delete, truncate on improve_keep, improve_runs, improve_rounds from authenticated;
