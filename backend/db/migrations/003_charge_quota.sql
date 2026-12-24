-- M1-12 fix 1: add the cost of a call that went over its reservation, even past the daily cap.
-- Safe to run more than once. Run it in the Supabase SQL editor after 002.
begin;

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

commit;
