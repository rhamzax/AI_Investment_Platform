-- M1-4: strategies, versions, tests, Strategist runs, daily limits.
-- Runs in one transaction, can run twice, only adds things. NOT run by the agent: Hamza runs it
-- (scripts/run_migration.py, or the Supabase SQL editor). schema.sql holds the same end state.
begin;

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

revoke execute on function public.take_quota(uuid, text, int, numeric) from public, anon, authenticated;
revoke execute on function public.refund_quota(uuid, text, numeric) from public, anon, authenticated;
grant execute on function public.take_quota(uuid, text, int, numeric) to service_role;
grant execute on function public.refund_quota(uuid, text, numeric) to service_role;

-- Adds the cost of a call that went over its reservation, even past the daily cap.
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

revoke execute on function public.charge_quota(numeric) from public, anon, authenticated;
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

commit;
