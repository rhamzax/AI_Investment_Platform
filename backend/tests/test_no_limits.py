"""An account marked no_limits passes the per-account limits, never the shared spend cap. Every other account keeps them."""
from decimal import Decimal
from types import SimpleNamespace

import pytest

from limits import quota


class DB:
    def __init__(self, meta, used=10, spend_ok=True):
        self.used, self.spend_ok, self.limits = used, spend_ok, []
        def get_user_by_id(uid):
            if meta is None:
                raise RuntimeError("auth is down")
            return SimpleNamespace(user=SimpleNamespace(app_metadata=meta))
        self.auth = SimpleNamespace(admin=SimpleNamespace(get_user_by_id=get_user_by_id))

    def rpc(self, name, p):
        self.limits.append(p["p_limit"])
        answer = "user_limit" if self.used >= p["p_limit"] else "ok" if self.spend_ok else "spend_limit"
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=answer))


def take(monkeypatch, db):
    monkeypatch.setattr(quota, "get_client", lambda: db)
    return quota.take("u", "strategist", 10, Decimal(5))


def test_marked_account_goes_past_the_limit(monkeypatch):
    assert take(monkeypatch, DB({"no_limits": True})) == "ok"


@pytest.mark.parametrize("meta", [{}, {"no_limits": False}, {"no_limits": "true"}, {"is_owner": True}, None])
def test_every_other_account_keeps_it(monkeypatch, meta):
    db = DB(meta)
    assert take(monkeypatch, db) == "user_limit" and db.limits == [10]


def test_the_spend_cap_still_holds(monkeypatch):
    assert take(monkeypatch, DB({"no_limits": True}, spend_ok=False)) == "spend_limit"
