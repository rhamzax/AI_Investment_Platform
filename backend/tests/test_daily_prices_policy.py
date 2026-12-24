"""daily_prices is readable by any signed-in user; theses and memos stay owner only."""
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
    assert 'create policy "owner read - theses"' in sql and 'create policy "owner read - memos"' in sql
