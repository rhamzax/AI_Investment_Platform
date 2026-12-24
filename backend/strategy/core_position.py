"""Recognise "Core Position" in an idea without a model call. User text gives only a ticker and an
amount; nothing else in it is read, so instructions in it are ignored."""
import re

from strategy.spec import CorePositionSpec, SpecError, parse_spec

_NAME = re.compile(r"core\s+position", re.IGNORECASE)
_WORD = re.compile(r"(?<![\w$.\-])[A-Z][A-Z0-9.\-]{0,9}(?![\w.\-])")
_AMOUNT = re.compile(r"\$\s?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?")
NO_TICKER = "Name a fund, for example: Run Core Position Trading on SOXL with $20,000"


def match_core(text: str) -> CorePositionSpec | None:
    """A Core spec when the text names the method, None when it does not. SpecError when it names the
    method without exactly one fund or amount, or with an amount outside the limits."""
    if not isinstance(text, str) or not _NAME.search(text):
        return None
    tickers = {w.rstrip(".-") for w in _WORD.findall(text)} - {"I"}  # "on SOXL." ends a sentence; "I" is a word
    if len(tickers) != 1:
        raise SpecError([NO_TICKER])
    amounts = _AMOUNT.findall(text)
    if len(amounts) > 1:
        raise SpecError(["Give one dollar amount, for example: Run Core Position Trading on SOXL with $20,000"])
    total = float(amounts[0][0].replace(",", "") + "." + (amounts[0][1] or "0")) if amounts else 20_000.0
    ticker = tickers.pop()
    return parse_spec({"version": 1, "kind": "core_position", "name": f"Core Position Trading on {ticker}",
                       "ticker": ticker, "base": total / 2, "m": 0.5, "buy_atr": 2.0, "sell_atr": 0.5})
