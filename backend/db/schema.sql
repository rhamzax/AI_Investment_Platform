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

create or replace function public.is_owner() returns boolean language sql stable set search_path = public as $$
  select coalesce((auth.jwt() -> 'app_metadata' ->> 'is_owner')::boolean, false) $$;

drop policy if exists "read own - positions" on positions;
create policy "read own - positions" on positions for select to authenticated
  using (user_id = (select auth.uid()));
drop policy if exists "read - tickers" on tickers;
create policy "read - tickers" on tickers for select to authenticated using (true);
drop policy if exists "owner read - theses" on theses;
create policy "owner read - theses" on theses for select to authenticated using ((select public.is_owner()));
drop policy if exists "owner read - memos" on memos;
create policy "owner read - memos" on memos for select to authenticated using ((select public.is_owner()));
-- Raw prices: any signed-in user, so Holdings values are right for non-owners.
drop policy if exists "allow all - daily_prices" on daily_prices;
drop policy if exists "owner read - daily_prices" on daily_prices;
drop policy if exists "read - daily_prices" on daily_prices;
create policy "read - daily_prices" on daily_prices for select to authenticated using (true);
-- raw_data_cache: no policy, so only the secret key can reach it.

revoke all on tickers, positions, raw_data_cache, theses, memos, daily_prices from anon;
revoke insert, update, delete, truncate on tickers, positions, raw_data_cache, theses, memos, daily_prices from authenticated;
revoke all on raw_data_cache from authenticated;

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
    source text not null check (source in ('strategist', 'edit', 'change')),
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
    kind text not null check (kind in ('strategist', 'backtest')),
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
    if p_kind is not null and p_kind not in ('strategist', 'backtest') then raise exception 'bad kind'; end if;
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
