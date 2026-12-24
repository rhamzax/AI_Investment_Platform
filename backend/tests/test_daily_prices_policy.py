"""daily_prices is readable by any signed-in user; theses and memos have no read policy (backend only)."""
from pathlib import Path

import pytest

DB = Path(__file__).resolve().parents[1] / "db"
FILES = [DB / "schema.sql", DB / "migrations" / "001_m0_auth.sql"]


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_daily_prices_read_policy(path):
    sql = path.read_text(encoding="utf-8")
    assert ('create policy "read - daily_prices" on daily_prices for select to authenticated using (true);'
            in sql)
    assert 'create policy "owner read - daily_prices"' not in sql
    # Both older names are dropped, so the file still runs twice.
    for old in ("allow all - daily_prices", "owner read - daily_prices", "read - daily_prices"):
        assert f'drop policy if exists "{old}" on daily_prices;' in sql


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_nobody_is_an_owner(path):
    sql = path.read_text(encoding="utf-8")
    code = "\n".join(line.split("--")[0] for line in sql.splitlines())  # comments may mention the word
    assert "is_owner" not in code.replace("drop function if exists public.is_owner()", "")
    assert "app_metadata" not in code and "raw_app_meta_data" not in code
    for table in ("theses", "memos"):
        assert f"create policy" not in "".join(s for s in code.split(";") if f"on {table} " in s and "drop" not in s)
        assert f'drop policy if exists "owner read - {table}" on {table};' in sql
    assert "revoke all on raw_data_cache, theses, memos from authenticated;" in sql


def test_migration_stops_until_the_account_id_is_filled_in():
    sql = (DB / "migrations" / "001_m0_auth.sql").read_text(encoding="utf-8")
    assert "'REPLACE-WITH-ACCOUNT-ID'::uuid" in sql  # not a uuid, so the script fails until it is replaced
    assert "@" not in sql  # no email in the file
