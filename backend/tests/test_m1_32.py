"""M1-32 (docs/design/M1-28.md): one_change, the Strategist's optional reason, the improve tables and the quota changes.
No database: the SQL is checked as text, and the quota code runs on a small fake."""
import copy
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from postgrest.exceptions import APIError
from pydantic import ValidationError

from agents.strategist import Built, StrategistReply, _judge
from improve.diff import DiffError, one_change
from limits import quota
from strategy.spec import parse_spec

DB_DIR = Path(__file__).resolve().parents[1] / "db"
RSI = {"indicator": "rsi", "period": 14}
BASE = {
    "version": 1, "name": "Dip buyer", "universe": ["AAA", "BBB"], "schedule": "daily_after_close",
    "entry": {"all": [{"left": RSI, "op": "<", "right": {"value": 30}}]},
    "exit": {"any": [{"left": RSI, "op": ">", "right": {"value": 55}}]},
    "sizing": {"type": "percent_of_equity", "value": 10}, "max_positions": 2,
}


def spec(**changes):
    return parse_spec({**copy.deepcopy(BASE), **changes})


def entry(*conds, group="all"):
    return {group: list(conds)}


def rsi_below(n, period=14):
    return {"left": {"indicator": "rsi", "period": period}, "op": "<", "right": {"value": n}}


OLD = spec()


# ---- one_change ----

def test_one_number_edited_and_the_text_says_both_values():
    c = one_change(OLD, spec(entry=entry(rsi_below(35))))
    assert (c.kind, c.where, c.numbers, c.adds_condition) == ("edited", "entry", 1, False)
    assert "35" in c.text and "30" in c.text and c.text.startswith("The buy rule now says")


def test_exit_rule_edit_reads_as_the_sell_rule():
    c = one_change(OLD, spec(exit={"any": [{"left": RSI, "op": ">", "right": {"value": 60}}]}))
    assert c.where == "exit" and "sell rule" in c.text and "60" in c.text and "55" in c.text


def test_two_numbers_in_one_condition_is_still_one_change():
    c = one_change(OLD, spec(entry=entry(rsi_below(35, period=10))))
    assert c.kind == "edited" and c.numbers == 2


def test_four_numbers_changed_is_refused():
    wide = {"left": {"indicator": "sma", "period": 10, "days_ago": 1, "times": 1.5}, "op": ">",
            "right": {"indicator": "sma", "period": 20}}
    narrow = {"left": {"indicator": "sma", "period": 20, "days_ago": 2, "times": 1.2}, "op": ">",
              "right": {"indicator": "sma", "period": 30}}
    with pytest.raises(DiffError) as e:
        one_change(spec(entry=entry(wide)), spec(entry=entry(narrow)))
    assert e.value.reason_code == "not_one_change"


def test_two_changes_are_refused():
    with pytest.raises(DiffError) as e:
        one_change(OLD, spec(entry=entry(rsi_below(35)), sizing={"type": "percent_of_equity", "value": 5}))
    assert e.value.reason_code == "not_one_change"


def test_edit_in_entry_plus_edit_in_exit_is_two_changes():
    with pytest.raises(DiffError):
        one_change(OLD, spec(entry=entry(rsi_below(35)), exit={"any": [{"left": RSI, "op": ">", "right": {"value": 60}}]}))


def test_no_change_is_refused():
    with pytest.raises(DiffError, match="No change") as e:
        one_change(OLD, spec(name="Another name"))  # the name is not a change
    assert e.value.reason_code == "not_one_change"


def test_stocks_or_schedule_changed_is_its_own_code():
    for new in (spec(universe=["AAA"]), spec(universe=["AAA", "CCC"]), spec(universe=["BBB", "AAA"]),
                spec(schedule="overnight", exit=None)):
        with pytest.raises(DiffError) as e:
            one_change(OLD, new)
        assert e.value.reason_code == "stocks_changed"


def test_added_condition_is_flagged_for_the_four_of_four_rule():
    extra = {"left": {"field": "close"}, "op": ">", "right": {"indicator": "sma", "period": 50}}
    c = one_change(OLD, spec(entry=entry(rsi_below(30), extra)))
    assert (c.kind, c.where, c.adds_condition) == ("added", "entry", True)
    assert c.text.startswith("Added to the buy rule:") and "50-day average" in c.text


def test_removed_condition():
    extra = {"left": {"field": "close"}, "op": ">", "right": {"indicator": "sma", "period": 50}}
    c = one_change(spec(entry=entry(rsi_below(30), extra)), OLD)
    assert (c.kind, c.adds_condition) == ("removed", False) and c.text.startswith("Removed from the buy rule:")


def test_replacing_a_condition_by_a_different_kind_is_two_changes():
    other = {"left": {"field": "close"}, "op": ">", "right": {"indicator": "sma", "period": 50}}
    with pytest.raises(DiffError):
        one_change(OLD, spec(entry=entry(other)))


def test_condition_order_alone_is_no_change():
    a, b = rsi_below(30), {"left": {"field": "close"}, "op": ">", "right": {"indicator": "sma", "period": 50}}
    with pytest.raises(DiffError, match="No change"):
        one_change(spec(entry=entry(a, b)), spec(entry=entry(b, a)))


def test_all_to_any_is_one_change():
    c = one_change(OLD, spec(entry=entry(rsi_below(30), group="any")))
    assert c.kind == "mode" and "any one of its conditions" in c.text and "all of its conditions" in c.text


def test_sizing_max_positions_and_rank_by():
    c = one_change(OLD, spec(sizing={"type": "percent_of_equity", "value": 5}))
    assert c.kind == "sizing" and "5% of equity" in c.text and "10%" in c.text
    c = one_change(OLD, spec(max_positions=1))
    assert c.kind == "max_positions" and "at most 1 stocks" in c.text
    rank = {"indicator": "rsi", "period": 14, "order": "lowest_first"}
    c = one_change(OLD, spec(rank_by=rank))
    assert c.kind == "rank_by" and "rsi(14), lowest first" in c.text and "no ranking" in c.text
    c = one_change(spec(rank_by=rank), spec(rank_by={**rank, "order": "highest_first"}))
    assert c.kind == "rank_by" and c.numbers == 1


# ---- I3: the optional reason ----

def reply(**kw):
    return StrategistReply.model_validate({"kind": "spec", "spec": BASE, **kw})


def test_reason_is_optional_and_reaches_built():
    out = _judge({"parsed": reply(reason="Buying earlier catches more dips.")}, False)
    assert isinstance(out, Built) and out.reason == "Buying earlier catches more dips."
    assert _judge({"parsed": reply()}, False).reason is None


@pytest.mark.parametrize("bad", ["It is profitable.", "A safe change", "I recommend it", "see http://x.io", "x" * 301, ""])
def test_bad_reason_is_refused(bad):
    with pytest.raises(ValidationError):
        reply(reason=bad)


def test_reason_does_not_stand_in_for_a_missing_part():
    with pytest.raises(ValidationError):
        StrategistReply.model_validate({"kind": "questions", "reason": "why"})


# ---- I4: the SQL, read as text ----

MIGRATION = (DB_DIR / "migrations" / "005_m1_28_improve.sql").read_text()
SCHEMA = (DB_DIR / "schema.sql").read_text()
TABLES = ("improve_keep", "improve_runs", "improve_rounds")


def squash(s):
    return re.sub(r"\s+", " ", s)


@pytest.mark.parametrize("sql", [MIGRATION, SCHEMA], ids=["migration", "schema"])
def test_tables_are_user_scoped_read_only_and_guarded(sql):
    s = squash(sql)
    for t in TABLES:
        assert f"alter table {t} enable row level security;" in s
        assert re.search(rf'create policy "read own - {t}" on {t} for select to authenticated using \(user_id = \(select auth\.uid\(\)\)\)', s)
        assert not re.search(rf"create policy [^;]* on {t} for (insert|update|delete|all)", s)
    assert "revoke all on improve_keep, improve_runs, improve_rounds from anon;" in s
    assert "revoke insert, update, delete, truncate on improve_keep, improve_runs, improve_rounds from authenticated;" in s
    for t in TABLES:  # every table has user_id not null → auth.users, cascade
        body = s.split(f"create table if not exists {t} (")[1].split("create ")[0]
        assert "user_id uuid not null references auth.users (id) on delete cascade" in body


@pytest.mark.parametrize("sql", [MIGRATION, SCHEMA], ids=["migration", "schema"])
def test_keep_improving_rules_are_in_the_database(sql):
    s = squash(sql)
    assert "create unique index if not exists improve_keep_one_on_idx on improve_keep (user_id) where enabled;" in s  # one per user
    assert "create unique index if not exists improve_runs_one_running_idx on improve_runs (user_id) where status = 'running';" in s
    assert "unique (run_id, n)" in s  # a round is never written twice
    assert "check (keep_id is null or (decision is null and new_version_id is null))" in s  # never changes the user's version
    assert "'day_limit'" in s and "'improve'" in s
    assert "beat_at timestamptz not null default now()" in s


def test_migration_is_one_transaction_and_has_the_same_tables_as_schema():
    assert MIGRATION.lstrip().startswith("begin;") and MIGRATION.rstrip().endswith("commit;")
    for t in TABLES:
        assert f"create table if not exists {t} (" in MIGRATION and f"create table if not exists {t} (" in SCHEMA
    assert "('strategist', 'edit', 'change', 'improve')" in MIGRATION + SCHEMA
    # Both files let take_quota take the new kind, and the usage check has it.
    for sql in (MIGRATION, SCHEMA):
        assert "p_kind not in ('strategist', 'backtest', 'improve')" in sql
        assert "check (kind in ('strategist', 'backtest', 'improve'))" in sql


# ---- quota: heartbeat column and sweep ----

class FakeQuery:
    def __init__(self, db, table):
        self.db, self.table, self.op, self.payload, self.filters, self.cols = db, table, "select", None, [], None

    def insert(self, row):
        self.op, self.payload = "insert", row
        return self

    def select(self, cols):
        self.cols = cols
        return self

    def update(self, fields):
        self.op, self.payload = "update", fields
        return self

    def eq(self, col, val):
        self.filters.append((col, val))
        return self

    def execute(self):
        self.db.log.append((self.table, self.op, self.cols, self.payload, self.filters))
        rows = self.db.rows
        if self.op == "insert":
            if any(r["status"] == "running" for r in rows):
                raise APIError({"code": "23505", "message": "dup", "details": None, "hint": None})
            rows.append({"id": f"id{len(rows)}", **self.payload})
            return SimpleNamespace(data=[rows[-1]])
        hit = [r for r in rows if all(r.get(c) == v for c, v in self.filters)]
        if self.op == "update":
            for r in hit:
                r.update(self.payload)
        return SimpleNamespace(data=hit)


class FakeClient:
    def __init__(self, rows):
        self.rows, self.log = rows, []

    def table(self, name):
        return FakeQuery(self, name)


def iso(minutes_ago):
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat()


def test_fresh_heartbeat_keeps_an_old_loop_running(monkeypatch):
    running = {"id": "old", "user_id": "u", "status": "running", "created_at": iso(120), "beat_at": iso(1)}
    db = FakeClient([running])
    monkeypatch.setattr(quota, "get_client", lambda: db)
    with pytest.raises(quota.JobRunning) as e:
        quota.insert_running("improve_runs", {"user_id": "u", "status": "running"}, "u", {}, age_column="beat_at")
    assert e.value.job_id == "old" and running["status"] == "running"
    assert any(cols == "id, beat_at" for _, op, cols, *_ in db.log if op == "select")


def test_stale_heartbeat_fails_the_loop_and_starts_the_new_one(monkeypatch):
    running = {"id": "old", "user_id": "u", "status": "running", "created_at": iso(1), "beat_at": iso(9)}
    db = FakeClient([running])
    monkeypatch.setattr(quota, "get_client", lambda: db)
    new_id = quota.insert_running("improve_runs", {"user_id": "u", "status": "running"}, "u", {"stop_reason": "error"},
                                  age_column="beat_at")
    assert running["status"] == "failed" and running["stop_reason"] == "error" and new_id != "old"


def test_default_still_reads_created_at(monkeypatch):
    running = {"id": "old", "user_id": "u", "status": "running", "created_at": iso(9)}
    monkeypatch.setattr(quota, "get_client", lambda: FakeClient([running]))
    quota.insert_running("backtests", {"user_id": "u", "status": "running"}, "u", {})
    assert running["status"] == "failed"


def test_sweep_fails_running_improve_runs_and_leaves_the_keep_switch(monkeypatch):
    updates = []

    class Q:
        def __init__(self, t):
            self.t = t

        def update(self, fields):
            self.fields = fields
            return self

        def eq(self, col, val):
            self.f = (col, val)
            return self

        def execute(self):
            updates.append((self.t, self.fields, self.f))

    monkeypatch.setattr(quota, "get_client", lambda: SimpleNamespace(table=Q))
    quota.sweep_running()
    tables = {t for t, *_ in updates}
    assert "improve_runs" in tables and "improve_keep" not in tables
    run = next(f for t, f, _ in updates if t == "improve_runs")
    assert run["status"] == "failed" and run["stop_reason"] == "error" and run["finished_at"]
