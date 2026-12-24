-- M0-3: accounts and data ownership (docs/design/M0-1.md section 5).
-- No begin/commit: the orchestrator applies it in one transaction. Safe to run twice. Deletes no rows.
-- NOT run by the agent: Hamza (or the orchestrator) runs it, and only after the owner account is flagged:
--   update auth.users set raw_app_meta_data = coalesce(raw_app_meta_data,'{}') || '{"is_owner":true}'
--   where email = '<owner email>';
-- schema.sql holds the same end state.

do $$ declare n int; begin
  select count(*) into n from auth.users where raw_app_meta_data->>'is_owner' = 'true';
  if n <> 1 then raise exception 'Expected exactly 1 owner, found %', n; end if;
end $$;

create or replace function public.is_owner() returns boolean language sql stable set search_path = public as $$
  select coalesce((auth.jwt() -> 'app_metadata' ->> 'is_owner')::boolean, false) $$;

-- Existing positions go to the owner.
alter table positions add column if not exists user_id uuid references auth.users (id) on delete cascade;
update positions set user_id = (select id from auth.users where raw_app_meta_data->>'is_owner' = 'true')
  where user_id is null;
alter table positions alter column user_id set not null;
create index if not exists positions_user_id_idx on positions (user_id);

drop policy if exists "allow all - tickers" on tickers;
drop policy if exists "allow all - positions" on positions;
drop policy if exists "allow all - raw_data_cache" on raw_data_cache;
drop policy if exists "allow all - theses" on theses;
drop policy if exists "allow all - memos" on memos;
drop policy if exists "allow all - daily_prices" on daily_prices;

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
drop policy if exists "owner read - daily_prices" on daily_prices;
drop policy if exists "allow all - daily_prices" on daily_prices;
drop policy if exists "read - daily_prices" on daily_prices;
create policy "read - daily_prices" on daily_prices for select to authenticated using (true);
-- raw_data_cache: no policy, so only the secret key can reach it.

-- Make writes fail with an error instead of silently matching 0 rows.
revoke all on tickers, positions, raw_data_cache, theses, memos, daily_prices from anon;
revoke insert, update, delete, truncate on tickers, positions, raw_data_cache, theses, memos, daily_prices from authenticated;
revoke all on raw_data_cache from authenticated;
