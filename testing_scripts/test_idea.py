"""
M1-17: an idea from typing to result, in the browser.

Checks meaning, not exact returns (prices change daily). Skips when the page
says the AI service is busy or unavailable. The strategies this makes belong to
the test account, and go when its fixture deletes the account.
"""

import re
import time
import uuid
from datetime import datetime

import pytest
from selenium.webdriver.common.by import By

IDEA = "Buy SPY when RSI drops below 30, sell when it rises above 55"
LIMIT_S = 55  # each test ends within 60 seconds
PCT = r"[▲▼]?\s?[+\-−]\d+\.\d%"  # signedPct: "▲ +5.5%" or "▼ −3.0%"
BUSY = re.compile(r"busy|unavailable|paused|used today", re.I)


def content(d) -> str:
    return d.find_element(By.TAG_NAME, "body").text


def buttons(d, text):
    return [b for b in d.find_elements(By.XPATH, f"//button[contains(normalize-space(.), '{text}')]") if b.is_displayed()]


def until(d, deadline, what, check):
    """Waits for check(d) to be truthy. Skips if the AI is busy; fails on anything else."""
    while time.time() < deadline:
        try:
            found = check(d)
            if found:
                return found
        except Exception:
            pass
        text = content(d)
        if BUSY.search(text):
            pytest.skip("AI service busy or unavailable: " + next(l for l in text.splitlines() if BUSY.search(l)))
        if re.search(r"couldn.t build this one|The test failed", text):
            raise AssertionError(f"{what}: the page shows a failure:\n{text[:600]}")
        time.sleep(0.5)
    raise AssertionError(f"timed out waiting for {what} at {d.current_url}:\n{content(d)[:600]}")


def pct(text: str) -> str:
    found = re.findall(PCT, text)
    assert found, f"no signed percentage in {text!r}"
    return found[0].strip()


def as_date(text: str) -> datetime:
    return datetime.strptime(text.strip(), "%b %d, %Y")


def test_idea_to_result(driver, signed_in, base_url):
    d = driver
    deadline = time.time() + LIMIT_S
    d.get(base_url + "/new")
    d.find_element(By.ID, "idea").send_keys(IDEA)
    buttons(d, "Test this idea")[0].click()
    until(d, deadline, "run started", lambda d: "run=" in d.current_url)
    assert IDEA in content(d), "the idea text is not shown on the progress screen"

    until(d, deadline, "rules", lambda d: buttons(d, "Run backtest"))
    assert IDEA in content(d)
    assert "SPY" in content(d), "the rules do not name SPY"
    assert "Simulated results, not investment advice." in content(d)
    buttons(d, "Run backtest")[0].click()

    until(d, deadline, "result page", lambda d: re.search(r"/strategies/[^/]+/v/\d+", d.current_url))
    until(d, deadline, "result", lambda d: "The numbers" in content(d))
    result_url = d.current_url
    text = content(d)
    assert "Simulated results, not investment advice." in text

    pairs = d.find_elements(By.XPATH, "//section[@aria-label='Returns']//div[p[normalize-space()='Your strategy'] or p[normalize-space()='SPY']]")
    labels = d.find_elements(By.XPATH, "//section[@aria-label='Returns']//p[contains(., ' · ')]")
    assert len(pairs) == 4 and len(labels) == 2, "expected strategy and SPY for built-on and held-out dates"
    numbers = [p.find_elements(By.TAG_NAME, "p")[1] for p in pairs]
    tops, spys = [pct(n.text) for n in numbers[::2]], [pct(n.text) for n in numbers[1::2]]
    # SPY is as prominent as the strategy.
    assert len({(n.value_of_css_property("font-size"), n.value_of_css_property("font-weight")) for n in numbers}) == 1
    assert len(re.findall(r"\d+\.\d points (?:ahead of|behind) SPY|Level with SPY", text)) == 2

    row = d.find_elements(By.XPATH, "//table[.//th[normalize-space()='Built on']]//tr[th[normalize-space()='Return']]/td")
    assert [pct(c.text) for c in row] == tops, "headline returns differ from the table"
    spy_row = d.find_elements(By.XPATH, "//table[.//th[normalize-space()='Built on']]//tr[th[contains(.,'SPY, same dates')]]/td")
    assert [pct(c.text) for c in spy_row] == spys, "SPY returns differ from the table"

    dates = []
    for label in labels:
        start, end = re.search(r"· (.+?) to (.+)$", label.text).groups()
        dates.append((as_date(start), as_date(end)))
    (a, b), (c, e) = dates
    assert a < b and c < e and b == c, f"dates are out of order: {dates}"

    if any(t not in ("0.0%",) for t in tops):
        assert "The test made no trades" not in text, "a non-zero return with no trades"

    # Phone width: no sideways scroll.
    d.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", dict(width=390, height=844, deviceScaleFactor=1, mobile=True))
    time.sleep(1)
    assert d.execute_script("return document.documentElement.scrollWidth - innerWidth") <= 0
    d.execute_cdp_cmd("Emulation.clearDeviceMetricsOverride", {})

    name = d.find_element(By.TAG_NAME, "h1").text
    d.get(result_url.split("/v/")[0])
    assert name in content(d)
    d.get(base_url + "/strategies")
    assert name in content(d), "the strategy is not listed on /strategies"
    d.get(base_url)
    assert name in content(d), "the strategy is not on Home"


def test_empty_idea_sends_nothing(driver, signed_in, base_url):
    d = driver
    d.get(base_url + "/new")
    d.execute_script(
        "window.__posts = []; const f = window.fetch; window.fetch = function (i, o) {"
        " if (o && String(o.method).toUpperCase() === 'POST') window.__posts.push(String(i));"
        " return f.apply(this, arguments); };"
    )
    d.find_element(By.ID, "idea").send_keys("   ")
    buttons(d, "Test this idea")[0].click()
    time.sleep(1)
    assert "Describe an idea first" in d.find_element(By.ID, "idea-error").text
    assert d.execute_script("return window.__posts") == []
    assert "run=" not in d.current_url


@pytest.mark.parametrize("path", ["/new?run={}", "/strategies/{}", "/strategies/{}/v/1"])
def test_unknown_ids_are_not_found(driver, signed_in, base_url, path):
    d = driver
    d.get(base_url + path.format(uuid.uuid4()))
    text = content(d)
    assert "Page not found" in text, text[:300]
