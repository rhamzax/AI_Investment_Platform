-- M0-3: accounts and data ownership (docs/design/M0-1.md section 5). Nobody is an owner: every account is the same.
-- No begin/commit: the orchestrator applies it in one transaction. Safe to run twice. Deletes no rows.
-- NOT run by the agent: Hamza (or the orchestrator) runs it.
-- BEFORE RUNNING: replace the one marker REPLACE-WITH-ACCOUNT-ID below with the id (auth.users.id) of the account
-- that gets the existing positions that have no user. Left as is, the script stops with an invalid uuid error.
-- schema.sql holds the same end state.

alter table positions add column if not exists user_id uuid references auth.users (id) on delete cascade;

do $$ declare acct uuid := 'REPLACE-WITH-ACCOUNT-ID'::uuid; begin
  if exists (select 1 from positions where user_id is null) and not exists (select 1 from auth.users where id = acct) then
    raise exception 'No account has that id: positions without a user need one that exists';
  end if;
  update positions set user_id = acct where user_id is null;
end $$;

alter table positions alter column user_id set not null;
create index if not exists positions_user_id_idx on positions (user_id);

drop function if exists public.is_owner();  -- earlier drafts made it; nobody is an owner now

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
drop policy if exists "owner read - memos" on memos;
-- theses, memos and raw_data_cache: no policy, so only the secret key (the backend) can reach them.
-- Raw prices: any signed-in user, so Holdings values are right.
drop policy if exists "owner read - daily_prices" on daily_prices;
drop policy if exists "read - daily_prices" on daily_prices;
create policy "read - daily_prices" on daily_prices for select to authenticated using (true);

-- Make writes fail with an error instead of silently matching 0 rows.
revoke all on tickers, positions, raw_data_cache, theses, memos, daily_prices from anon;
revoke insert, update, delete, truncate on tickers, positions, raw_data_cache, theses, memos, daily_prices from authenticated;
revoke all on raw_data_cache, theses, memos from authenticated;
