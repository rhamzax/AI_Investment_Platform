"""A second, plain, slow backtester written from docs/SPEC.md 4-6, docs/design/M1-2.md and the M1-20 brief.

It imports nothing from backend/backtest or backend/strategy. Exact Fractions everywhere; rounding
only at the very end (money to cents, percent and Sharpe to 2 places, half to even).
Open readings of the documents are listed in QUESTIONS.md (Q1..Q15).

Input bars: {ticker: [(date, open, high, low, close, volume), ...]} with Fraction prices, oldest first.
"""
from decimal import Decimal, getcontext
from fractions import Fraction as F

BUY = F(10005, 10000)
SELL = F(9995, 10000)
START_CASH = F(100000)
O, H, L, C, V = 1, 2, 3, 4, 5
FIELD = {"open": O, "high": H, "low": L, "close": C, "volume": V}


def fl(x):
    return F(str(x))


class Series:
    """One ticker's bars plus lazily built indicator lists (one entry per bar, None = not enough history)."""

    def __init__(self, rows):
        self.rows = rows
        self.index = {r[0]: i for i, r in enumerate(rows)}
        self.cache = {}

    def field(self, name):
        k = FIELD[name]
        return [r[k] for r in self.rows]

    def indicator(self, kind, n, of):
        key = (kind, n, of)
        if key not in self.cache:
            self.cache[key] = self._build(kind, n, of)
        return self.cache[key]

    def _build(self, kind, n, of):
        x = self.field(of)
        out = [None] * len(x)
        if kind == "sma":
            for i in range(n - 1, len(x)):
                out[i] = sum(x[i - n + 1:i + 1]) / n
        elif kind == "highest":
            for i in range(n - 1, len(x)):
                out[i] = max(x[i - n + 1:i + 1])
        elif kind == "lowest":
            for i in range(n - 1, len(x)):
                out[i] = min(x[i - n + 1:i + 1])
        elif kind == "ema":  # Q1: seeded with the SMA of the first n values
            if len(x) >= n:
                out[n - 1] = sum(x[:n]) / n
                a = F(2, n + 1)
                for i in range(n, len(x)):
                    out[i] = a * x[i] + (1 - a) * out[i - 1]
        elif kind == "rsi":  # Q2: Wilder
            if len(x) > n:
                d = [None] + [x[i] - x[i - 1] for i in range(1, len(x))]
                g = sum(max(v, 0) for v in d[1:n + 1]) / n
                lo = sum(max(-v, 0) for v in d[1:n + 1]) / n
                for i in range(n, len(x)):
                    if i > n:
                        g = (g * (n - 1) + max(d[i], 0)) / n
                        lo = (lo * (n - 1) + max(-d[i], 0)) / n
                    if lo == 0:
                        out[i] = F(100) if g > 0 else F(50)
                    else:
                        out[i] = 100 - 100 / (1 + g / lo)
        else:
            raise ValueError(kind)
        return out


def operand(s, op, i):
    """Value of one side of a comparison at bar index i of the ticker (None when unknown)."""
    if "value" in op:
        return fl(op["value"])
    j = i - op.get("days_ago", 0)
    if j < 0:
        return None
    if "field" in op:
        v = s.rows[j][FIELD[op["field"]]]
    else:
        v = s.indicator(op["indicator"], op["period"], op.get("of", "close"))[j]
    if v is None:
        return None
    if "times" in op:
        v = v * fl(op["times"])
    return v


def compare(s, c, i):
    a, b = operand(s, c["left"], i), operand(s, c["right"], i)
    if a is None or b is None:
        return False
    op = c["op"]
    if op == "<":
        return a < b
    if op == ">":
        return a > b
    if i < 1:
        return False
    pa, pb = operand(s, c["left"], i - 1), operand(s, c["right"], i - 1)  # Q3
    if pa is None or pb is None:
        return False
    if op == "crosses_above":
        return pa <= pb and a > b
    return pa >= pb and a < b


def group_holds(group, test):
    """Returns (holds, indexes of the conditions that are true) for an all/any group."""
    conds = group["all"] if "all" in group else group["any"]
    res = [test(c) for c in conds]
    ok = all(res) if "all" in group else any(res)
    return ok, [k for k, r in enumerate(res) if r]


def rnd(x, places):
    return None if x is None else round(F(x), places)


def metrics(vals, start_value, trades_in_period):
    """vals: daily closing values of the period, start_value: value before its first day."""
    peak, worst = start_value, F(0)
    for v in vals:
        peak = max(peak, v)
        worst = max(worst, (peak - v) / peak)
    wins = sum(1 for t in trades_in_period if t["shares"] * t["sell_price"] > t["shares"] * t["buy_price"])
    prev, rets = start_value, []
    for v in vals:
        rets.append(v / prev - 1)  # Q12
        prev = v
    sharpe = None
    if len(rets) >= 2:
        m = sum(rets) / len(rets)
        var = sum((r - m) ** 2 for r in rets) / (len(rets) - 1)
        if var != 0:
            getcontext().prec = 50
            dm = Decimal(m.numerator) / Decimal(m.denominator)
            dv = Decimal(var.numerator) / Decimal(var.denominator)
            sharpe = F(str(dm / dv.sqrt() * Decimal(252).sqrt()))
    ret = (vals[-1] / start_value - 1) * 100
    return {
        "return_raw": ret,
        "return_pct": rnd(ret, 2),
        "max_drawdown_pct": rnd(worst * 100, 2),
        "trades": len(trades_in_period),
        "win_rate_pct": rnd(F(wins * 100, len(trades_in_period)), 2) if trades_in_period else None,
        "sharpe": rnd(sharpe, 2),
        "start_value": start_value,
        "end_value": vals[-1],
    }


def simulate(spec, bars, spy_rows, start, end, conv=frozenset()):
    """conv names the alternative reading of an unclear rule (QUESTIONS.md). Empty = the primary reading.
    hold_bars: Q5, max_holding_days counts the stock's own bars. wait_blocks: Q11, a position whose
    sell is still waiting takes a slot at the next decision. list_order: Q16, ties go by the order the user
    listed the tickers in, not alphabetically."""
    days = [r[0] for r in spy_rows if start <= r[0] <= end]
    n = len(days)
    ser = {t: Series(bars[t]) for t in spec["universe"]}
    sched = spec["schedule"]
    maxpos = spec["max_positions"]
    pct = fl(spec["sizing"]["value"]) / 100
    entry, exit_ = spec.get("entry"), spec.get("exit")
    rank = spec.get("rank_by")

    cash = START_CASH
    held = {}        # ticker -> dict(shares, price, buy_i, buy_date)
    pend_sell = {}   # ticker -> reason (daily_after_close only)
    pend_buy = []    # dicts(ticker, target), oldest first (Q8)
    last_close = {}
    values, cashes, fills, trades = [], [], [], []

    def sell(t, d, price, reason):
        nonlocal cash
        p = held.pop(t)
        cash += p["shares"] * price
        fills.append((d, t, "sell", p["shares"], price))
        trades.append({"ticker": t, "buy_date": p["buy_date"], "shares": p["shares"], "buy_price": p["price"],
                       "sell_date": d, "sell_price": price, "reason": reason})

    def buy(order, i, d, price):
        nonlocal cash
        shares = int(min(order["target"], cash) / price)  # floor, both positive
        if shares > 0:
            cash -= shares * price
            t = order["ticker"]
            held[t] = {"shares": shares, "price": price, "buy_i": i, "buy_date": d, "buy_bi": ser[t].index[d]}
            fills.append((d, order["ticker"], "buy", shares, price))

    for i, d in enumerate(days):
        bar = {t: s.rows[s.index[d]] for t, s in ser.items() if d in s.index}

        if sched == "daily_after_close":
            for t in sorted(pend_sell):
                if t in bar:
                    sell(t, d, bar[t][O] * SELL, pend_sell.pop(t))
            keep = []
            for order in pend_buy:
                t = order["ticker"]
                if t not in bar or len(held) >= maxpos:  # waits for a bar / a free slot
                    keep.append(order)
                    continue
                buy(order, i, d, bar[t][O] * BUY)       # Q9: zero shares drops the order
            pend_buy = keep
        elif sched == "overnight":
            for t in sorted(held):                     # sell everything at the open
                if t in bar:
                    sell(t, d, bar[t][O] * SELL, "next_open")
            for order in pend_buy:                      # orders last one day
                t = order["ticker"]
                if t in bar and t not in held and len(held) < maxpos:
                    buy(order, i, d, bar[t][C] * BUY)
            pend_buy = []
        else:  # open_to_close
            for order in pend_buy:
                t = order["ticker"]
                if t in bar and len(held) < maxpos:
                    buy(order, i, d, bar[t][O] * BUY)
            pend_buy = []

        for t in bar:
            last_close[t] = bar[t][C]
        if sched == "open_to_close":
            for t in sorted(held):
                sell(t, d, bar[t][C] * SELL, "same_close")
        value = cash + sum(p["shares"] * last_close[t] for t, p in held.items())
        values.append(value)
        cashes.append(cash)

        if i == n - 1:
            break  # orders decided on the last day are never filled

        # ---- decide after the close, from data up to today's close ----
        cands = []
        for t in spec["universe"]:
            if t not in bar:
                continue  # no bar, no decision
            s, bi = ser[t], ser[t].index[d]
            if sched == "daily_after_close":
                if t in held:
                    if t in pend_sell:
                        continue
                    p = held[t]

                    def test(c, s=s, bi=bi, p=p):
                        if "rule" not in c:
                            return compare(s, c, bi)
                        close = s.rows[bi][C]
                        if c["rule"] == "max_holding_days":
                            age = bi - p["buy_bi"] if "hold_bars" in conv else i - p["buy_i"]  # Q5
                            return age >= c["value"]
                        if c["rule"] == "stop_loss_pct":
                            return close <= p["price"] * (1 - fl(c["value"]) / 100)    # Q4
                        return close >= p["price"] * (1 + fl(c["value"]) / 100)

                    ok, k = group_holds(exit_, test)
                    if ok:
                        pend_sell[t] = ("all" if "all" in exit_ else "any", k, exit_["all"] if "all" in exit_ else exit_["any"])
                    continue
                if any(o["ticker"] == t for o in pend_buy):
                    continue
            else:
                if t in held and held[t]["buy_i"] < i:
                    continue  # a sell still waiting: it cannot be bought again (Q11)
            if entry is None or group_holds(entry, lambda c: compare(s, c, bi))[0]:
                cands.append(t)

        def sort_key(t):
            tie = spec["universe"].index(t) if "list_order" in conv else t  # Q16
            if rank is None:
                return (0, 0, tie)
            v = ser[t].indicator(rank["indicator"], rank["period"], "close")[ser[t].index[d]]
            if v is None:
                return (1, 0, tie)  # Q10
            return (0, v if rank["order"] == "lowest_first" else -v, tie)

        cands.sort(key=sort_key)
        if sched == "daily_after_close":
            slots = maxpos - (len(held) - len(pend_sell)) - len(pend_buy)
        elif "wait_blocks" in conv:
            slots = maxpos - sum(1 for p in held.values() if p["buy_i"] < i)
        else:
            slots = maxpos
        for t in cands[:max(slots, 0)]:
            pend_buy.append({"ticker": t, "target": pct * value})

    n_held = n * 30 // 100
    k = n - n_held
    split_date = days[k] if n_held else None
    ins = [t for t in trades if split_date is None or t["sell_date"] < split_date]
    out = [t for t in trades if split_date is not None and t["sell_date"] >= split_date]

    # SPY: bought at the first day's open with slippage, whole shares, held to the end
    spy_by_date = {r[0]: r for r in spy_rows}
    sh = int(START_CASH / (spy_by_date[days[0]][O] * BUY))
    spy_cash = START_CASH - sh * spy_by_date[days[0]][O] * BUY
    spy_vals = [spy_cash + sh * spy_by_date[d][C] for d in days]

    def both(vals, tin, tout):
        a = metrics(vals[:k], START_CASH if vals is values else spy_vals_start(vals), tin)
        b = metrics(vals[k:], vals[k - 1], tout) if n_held else None
        return a, b

    def spy_vals_start(_):
        return START_CASH

    res = {"schedule": sched, "days": days, "values": values, "cash": cashes, "fills": fills, "trades": trades,
           "split_date": split_date, "final_value": values[-1], "open_positions": sorted(held)}
    res["in_sample"], res["held_out"] = both(values, ins, out)
    res["spy_in_sample"], res["spy_held_out"] = both(spy_vals, [], [])
    res["spy_values"] = spy_vals
    res["vs_spy_points"] = rnd(res["in_sample"]["return_raw"] - res["spy_in_sample"]["return_raw"], 2)
    return res
