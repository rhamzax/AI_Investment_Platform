begin;
-- M2-1: practice brokerage (docs/design/M2-1.md). Cash and holdings are always worked out from filled
-- orders, never stored twice. Only the backend writes: users may read their own rows.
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
commit;
