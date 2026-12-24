"""M1-16: a second model when the first is busy, and prices kept in prices_daily. No network: fake model, fake table."""
import copy
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal as D
from types import SimpleNamespace

import pytest

from agents import llm as llm_mod, strategist as agent
from agents.strategist import BUSY_MESSAGE, Built, Failed, run_strategist
from limits import quota
from market import CachedProvider, ProviderUnavailableError, SampleProvider
from routes import strategist
from test_m1_routes import ME, SPEC, client, db, use_llm  # noqa: F401 (fixtures)
from test_strategist import FakeLLM, GOOD

PRIMARY, FALLBACK = "google_genai:gemini-3.5-flash-lite", "google_genai:gemini-3.8-flash"


class Busy(Exception):
    def __init__(self, code):
        super().__init__(f"{code} error")
        self.code = code


@pytest.fixture(autouse=True)
def models(monkeypatch):
    for name in ("AGENT_MODEL", "STRATEGIST_MODEL", "STRATEGIST_FALLBACK_MODEL", "STRATEGIST_MAX_CALL_CENTS"):
        monkeypatch.delenv(name, raising=False)


# ---- which errors fall back ----

@pytest.mark.parametrize("e", [Busy(503), Busy(429), Busy(500), TimeoutError("x"),
                               RuntimeError("503 UNAVAILABLE. The model is overloaded")])
def test_busy_errors(e):
    assert agent._is_busy(e)


def test_busy_error_inside_a_wrapper():
    try:
        try:
            raise Busy(503)
        except Busy as inner:
            raise RuntimeError("Error calling model") from inner
    except RuntimeError as e:
        assert agent._is_busy(e)


@pytest.mark.parametrize("e", [Busy(400), Busy(401), Busy(403), RuntimeError("API key not valid"), ValueError("bad")])
def test_bad_key_or_request_is_not_busy(e):
    assert not agent._is_busy(e)


# ---- the fallback ----

def test_a_busy_model_hands_the_rest_of_the_run_to_the_fallback():
    main, other = FakeLLM(Busy(503)), FakeLLM(GOOD)
    res = run_strategist(main, "Buy SPY when it is oversold, sell when it recovers", fallback_llm=other)
    assert isinstance(res.outcome, Built) and len(main.calls) == len(other.calls) == 1
    assert [u.fallback for u in res.usage] == [False, True] and res.tries == 2


def test_the_fallback_keeps_the_run_after_a_bad_reply():
    bad = {"kind": "spec", "spec": {**SPEC, "extra": 1}}
    main, other = FakeLLM(Busy(429)), FakeLLM(bad, GOOD)
    res = run_strategist(main, "Buy SPY when it is oversold, sell when it recovers", fallback_llm=other)
    assert isinstance(res.outcome, Built) and len(main.calls) == 1 and len(other.calls) == 2 and res.tries == 3


def test_three_tries_still_the_most_calls():
    main, other = FakeLLM(Busy(503)), FakeLLM(Busy(503), Busy(503))
    res = run_strategist(main, "Buy SPY when it is oversold, sell when it recovers", fallback_llm=other)
    assert res.outcome == Failed("model_error", BUSY_MESSAGE) and len(res.usage) == 2  # the fallback failing ends the run


def test_a_busy_third_try_has_no_one_left_to_hand_to():
    bad = {"kind": "spec", "spec": {**SPEC, "extra": 1}}
    main = FakeLLM(bad, bad, Busy(503))
    other = FakeLLM()
    res = run_strategist(main, "Buy SPY when it is oversold, sell when it recovers", fallback_llm=other)
    assert res.outcome == Failed("model_error", BUSY_MESSAGE) and not other.calls and len(res.usage) == 3


def test_no_fallback_still_says_busy():
    res = run_strategist(FakeLLM(Busy(503)), "Buy SPY when it is oversold, sell when it recovers")
    assert res.outcome == Failed("model_error", BUSY_MESSAGE)


def test_a_bad_key_does_not_fall_back():
    main, other = FakeLLM(Busy(401)), FakeLLM(GOOD)
    res = run_strategist(main, "Buy SPY when it is oversold, sell when it recovers", fallback_llm=other)
    assert res.outcome == Failed("model_error", agent.MODEL_ERROR_MESSAGE) and not other.calls


def test_before_call_runs_for_the_fallback_call_too():
    seen = []
    run_strategist(FakeLLM(Busy(503)), "Buy SPY when it is oversold, sell when it recovers", fallback_llm=FakeLLM(GOOD), before_call=lambda: seen.append(1))
    assert len(seen) == 2


def test_busy_message_tells_the_user_the_idea_was_kept():
    assert "busy" in BUSY_MESSAGE and "not used up" in BUSY_MESSAGE


# ---- the setting ----

def test_fallback_setting(monkeypatch):
    assert llm_mod.fallback_model() == "google_genai:gemini-3.5-flash"                      # unset: the default
    monkeypatch.setenv("STRATEGIST_FALLBACK_MODEL", "")
    assert llm_mod.fallback_model() is None                          # empty: off
    monkeypatch.setenv("STRATEGIST_FALLBACK_MODEL", PRIMARY)
    assert llm_mod.fallback_model() is None                          # same as the main model: nothing to switch to


def test_a_fallback_that_cannot_be_built_means_no_fallback(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert agent.get_strategist_fallback_llm() is None


# ---- cost ----

def test_reservation_covers_the_dearer_model(monkeypatch):
    base = D(5)
    assert strategist.reserve_cents() == base                        # output is capped at MAX_OUTPUT_TOKENS, so no scaling (M1-18 fix 1)
    monkeypatch.setenv("STRATEGIST_FALLBACK_MODEL", "")
    assert strategist.reserve_cents() == base                        # fallback off: as before
    monkeypatch.setenv("STRATEGIST_FALLBACK_MODEL", "google_genai:unknown")
    assert strategist.reserve_cents() == base                        # an unknown model is priced as the dearest, and still fits


def test_settle_prices_each_call_as_the_model_that_answered(db):
    a = SimpleNamespace(input_tokens=1_000_000, output_tokens=0, fallback=False)
    b = SimpleNamespace(input_tokens=1_000_000, output_tokens=0, fallback=True)
    assert strategist._settle(ME, [a]) == D("30")                    # $0.30 per million tokens, in cents
    assert strategist._settle(ME, [b]) == D("150")


def test_settle_keeps_the_whole_reservation_for_a_failed_call(db):
    cost = strategist._settle(ME, [SimpleNamespace(input_tokens=None, output_tokens=None, fallback=True)])
    assert cost == strategist.reserve_cents()


# ---- through the route ----

def test_route_busy_everywhere_says_so_and_gives_the_idea_back(client, db, monkeypatch):
    use_llm(monkeypatch)
    monkeypatch.setattr(strategist, "get_strategist_llm", lambda: FakeLLM(Busy(503)))
    monkeypatch.setattr(strategist, "get_strategist_fallback_llm", lambda: FakeLLM(Busy(503)))
    client.post("/strategist/runs", json={"idea": "Buy AAA when oversold, sell when it recovers"})
    run = db.tables["agent_runs"][0]
    assert run["status"] == "failed" and run["error"] == BUSY_MESSAGE and run["tries"] == 2
    assert ("refund_quota", {"p_user": ME, "p_kind": "strategist"}) in [(n, {k: p[k] for k in ("p_user", "p_kind")})
                                                                        for n, p in db.rpc_calls if n == "refund_quota"]
    assert not db.tables.get("strategy_versions")


def test_route_uses_the_fallback_and_saves(client, db, monkeypatch):
    monkeypatch.setattr(strategist, "get_strategist_llm", lambda: FakeLLM(Busy(503)))
    monkeypatch.setattr(strategist, "get_strategist_fallback_llm", lambda: FakeLLM(GOOD))
    client.post("/strategist/runs", json={"idea": "Buy AAA when oversold, sell when it recovers"})
    run = db.tables["agent_runs"][0]
    assert run["status"] == "done" and run["error"] is None
    assert D(str(run["cost_cents"])) > 0


# ---- prices_daily ----

class FakeTable:
    """Enough of the Supabase table builder: select/eq/gte/lte/lt/order/range, upsert, delete. Serves at most `cap` rows."""

    def __init__(self, cap=1000):
        self.rows, self.cap, self.requests, self.fail = [], cap, 0, False

    def __call__(self):
        return Q(self)


class Q:
    def __init__(self, t):
        self.t, self.op, self.f, self.span, self.payload = t, "select", [], (0, 10**9), None

    def select(self, _="*"):
        return self

    def upsert(self, rows, on_conflict):
        assert on_conflict == "ticker,date"
        self.op, self.payload = "upsert", rows
        return self

    def delete(self):
        self.op = "delete"
        return self

    def eq(self, c, v):
        self.f.append(lambda r: r[c] == v)
        return self

    def gte(self, c, v):
        self.f.append(lambda r: r[c] >= v)
        return self

    def lte(self, c, v):
        self.f.append(lambda r: r[c] <= v)
        return self

    def lt(self, c, v):
        self.f.append(lambda r: r[c] < v)
        return self

    def order(self, c):
        return self

    def range(self, a, b):
        self.span = (a, min(b + 1, a + self.t.cap))
        return self

    def execute(self):
        t = self.t
        if t.fail:
            raise RuntimeError("database down")
        t.requests += 1
        if self.op == "upsert":
            fresh = {(n["ticker"], n["date"]): n for n in copy.deepcopy(self.payload)}  # one pass, not one per row
            t.rows[:] = [r for r in t.rows if (r["ticker"], r["date"]) not in fresh] + list(fresh.values())
            return SimpleNamespace(data=self.payload)
        hit = [r for r in t.rows if all(f(r) for f in self.f)]
        if self.op == "delete":
            t.rows[:] = [r for r in t.rows if r not in hit]
            return SimpleNamespace(data=hit)
        hit.sort(key=lambda r: r["date"])
        return SimpleNamespace(data=copy.deepcopy(hit[self.span[0]:self.span[1]]))


class Counting:
    def __init__(self, inner=None, error=None):
        self.inner, self.error, self.calls = inner or SampleProvider(), error, 0

    def get_bars(self, ticker, start, end):
        self.calls += 1
        if self.error:
            raise self.error
        return self.inner.get_bars(ticker, start, end)


START = date(2020, 1, 2)
END = date.today() - timedelta(days=30)  # in the past, so the memory cache would keep it too
TODAY = datetime.now(timezone.utc).date().isoformat()


def new(table, inner=None):
    inner = inner or Counting()
    return CachedProvider(inner, table=table), inner


def test_a_second_process_reads_the_table_not_the_provider():
    table = FakeTable()
    first, inner = new(table)
    bars = first.get_bars("AAA", START, END)
    assert inner.calls == 1 and len(table.rows) == len(bars) and {r["fetched_on"] for r in table.rows} == {TODAY}
    second, inner2 = new(table)  # a restart: empty memory, same table
    assert second.get_bars("AAA", START, END) == bars and inner2.calls == 0


def test_rows_from_an_earlier_day_are_replaced_whole_not_mixed():
    table = FakeTable()
    new(table)[0].get_bars("AAA", START, END)
    old = (datetime.now(timezone.utc).date() - timedelta(days=1)).isoformat()
    for r in table.rows:
        r.update(fetched_on=old, close="0.5", open="0.5", high="0.5", low="0.5")  # a price from before a split
    other = CachedProvider(Counting(), table=table)
    bars = other.get_bars("AAA", START + timedelta(days=100), END)  # a narrower range: old rows outside it must go too
    assert other._inner.calls == 1 and all(b.close != D("0.5") for b in bars)
    assert {r["fetched_on"] for r in table.rows} == {TODAY} and all(r["close"] != "0.5" for r in table.rows)


def test_one_stale_row_means_a_whole_refresh():
    table = FakeTable()
    new(table)[0].get_bars("AAA", START, END)
    table.rows[5]["fetched_on"] = "2000-01-01"
    again, inner = new(table)
    again.get_bars("AAA", START, END)
    assert inner.calls == 1 and {r["fetched_on"] for r in table.rows} == {TODAY}


def test_other_tickers_are_not_touched():
    table = FakeTable()
    a, _ = new(table)
    a.get_bars("AAA", START, END)
    b = [r for r in table.rows]
    a.get_bars("BBB", START, END)
    assert all(r in table.rows for r in b)


def test_reads_past_the_row_limit():
    table = FakeTable(cap=1000)
    start = date(2014, 1, 2)
    n = len(SampleProvider().get_bars("AAA", start, END))
    assert n > 2000  # more than two pages, so one request would have lost rows
    new(table)[0].get_bars("AAA", start, END)
    again, inner = new(table)
    assert len(again.get_bars("AAA", start, END)) == n and inner.calls == 0


def test_a_server_that_sends_fewer_than_a_page_is_still_read_to_the_end():
    table = FakeTable(cap=300)
    n = len(SampleProvider().get_bars("AAA", START, END))
    new(table)[0].get_bars("AAA", START, END)
    again, inner = new(table)
    assert len(again.get_bars("AAA", START, END)) == n and inner.calls == 0


def test_a_failed_refresh_is_an_error_not_old_prices():
    table = FakeTable()
    new(table)[0].get_bars("AAA", START, END)
    for r in table.rows:
        r["fetched_on"] = "2000-01-01"
    broken = CachedProvider(Counting(error=ProviderUnavailableError("down")), table=table)
    with pytest.raises(ProviderUnavailableError):
        broken.get_bars("AAA", START, END)
    assert all(r["fetched_on"] == "2000-01-01" for r in table.rows)  # nothing was thrown away


def test_stored_history_that_stops_short_is_downloaded_again():
    table = FakeTable()
    new(table)[0].get_bars("AAA", START, END - timedelta(days=60))
    again, inner = new(table)
    assert len(again.get_bars("AAA", START, END)) > 0 and inner.calls == 1


def test_a_database_error_falls_back_to_the_provider():
    table = FakeTable()
    table.fail = True
    p, inner = new(table)
    assert p.get_bars("AAA", START, END) and inner.calls == 1


def test_a_bad_stored_row_is_not_trusted():
    table = FakeTable()
    new(table)[0].get_bars("AAA", START, END)
    table.rows[3]["close"] = "-1"
    again, inner = new(table)
    assert all(b.close > 0 for b in again.get_bars("AAA", START, END)) and inner.calls == 1


def test_no_table_works_as_before():
    p = CachedProvider(Counting())
    assert p.get_bars("AAA", START, END) and p._inner.calls == 1


def test_the_backtest_provider_uses_the_prices_table():
    from routes import backtests
    assert backtests.provider._table is not None
