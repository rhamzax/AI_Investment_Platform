begin;
-- M1-28: agents that keep improving a strategy (docs/design/M1-28.md, section 7 and 7A).
-- NOT YET RUN. Hamza runs it. Needs his approval first (rule 10, decision D1).
-- Only the backend writes: users may read their own rows.

-- 'improve' is a new source of a version and a new daily-limit kind.
alter table strategy_versions drop constraint if exists strategy_versions_source_check;
alter table strategy_versions add constraint strategy_versions_source_check
    check (source in ('strategist', 'edit', 'change', 'improve'));
alter table usage drop constraint if exists usage_kind_check;
alter table usage add constraint usage_kind_check check (kind in ('strategist', 'backtest', 'improve'));

-- Same as before, except 'improve' is an allowed kind.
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

-- "Keep improving": the user's switch for one strategy. It outlives any one run: each day's work is an
-- improve_runs row with keep_id set. A restart fails the running row, never this one, and the next start
-- picks the switch up again (enabled, resume_at passed, no running run).
create table if not exists improve_keep (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users (id) on delete cascade,
    strategy_id uuid not null references strategies (id) on delete cascade,
    base_version_id uuid not null references strategy_versions (id) on delete cascade,
    enabled boolean not null default true,
    -- Why it is off: the user stopped it, or that many runs in a row kept nothing, or a price fetch failed.
    stop_reason text check (stop_reason in ('user', 'no_gain', 'error')),
    max_empty_runs int not null default 3 check (max_empty_runs between 1 and 10),
    resume_at timestamptz not null default now(),  -- no run starts before this: the next UTC day after the spending limit
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    constraint improve_keep_reason_when_off check (enabled = (stop_reason is null))
);
-- At most one switch that is on, per user.
create unique index if not exists improve_keep_one_on_idx on improve_keep (user_id) where enabled;
create index if not exists improve_keep_user_idx on improve_keep (user_id, created_at desc);

create table if not exists improve_runs (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users (id) on delete cascade,
    strategy_id uuid not null references strategies (id) on delete cascade,
    base_version_id uuid not null references strategy_versions (id) on delete cascade,
    keep_id uuid references improve_keep (id) on delete cascade,  -- set for a day's run of "Keep improving"
    status text not null check (status in ('running', 'done', 'failed', 'stopped')),
    -- day_limit: today's spending limit was reached. A keep run waits for the next day. Any other run ends there.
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
    beat_at timestamptz not null default now(),  -- updated each round, so a running loop is never called stale
    finished_at timestamptz,
    -- "Keep improving" only saves suggestions: it never accepts, so the user's version never changes.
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
    unique (run_id, n)  -- a round written twice (a retry after a restart) fails instead of doubling
);

alter table improve_keep enable row level security;
alter table improve_runs enable row level security;
alter table improve_rounds enable row level security;
create policy "read own - improve_keep" on improve_keep for select to authenticated using (user_id = (select auth.uid()));
create policy "read own - improve_runs" on improve_runs for select to authenticated using (user_id = (select auth.uid()));
create policy "read own - improve_rounds" on improve_rounds for select to authenticated using (user_id = (select auth.uid()));
-- No insert, update or delete policy: only FastAPI writes.
revoke all on improve_keep, improve_runs, improve_rounds from anon;
revoke insert, update, delete, truncate on improve_keep, improve_runs, improve_rounds from authenticated;
commit;
