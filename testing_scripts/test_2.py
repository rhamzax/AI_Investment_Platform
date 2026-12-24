"""
Test case 2: Refreshing prices and confirming the price data is updated to
the most recent trading day.

"Most recent trading day" is the latest close yfinance has for the held
tickers: today once the market has opened on a trading day, otherwise the
previous trading day (e.g. Friday when run on a weekend). The test checks
against that instead of today's date so it passes whenever it runs.

Precondition: the holdings page has at least one position. The test setup
adds TICKER if needed.
"""

import yfinance as yf
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from conftest import held_tickers

# The backend syncs every held ticker from yfinance one at a time.
SYNC_TIMEOUT_S = 120

# Held during the test so there is at least one position to refresh.
TICKER = "C"

REFRESH_BUTTON = (By.XPATH, "//button[normalize-space()='Refresh Prices']")
SYNCING_BUTTON = (By.XPATH, "//button[starts-with(normalize-space(), 'Syncing')]")
SUBTITLE = (By.XPATH, "//button[normalize-space()='Refresh Prices']/following-sibling::p")
CHART_END_DATE = (By.XPATH, "//p[normalize-space()='Portfolio value']/ancestor::div[contains(@class, 'rounded-2xl')][1]/div[last()]/span[last()]")


def latest_trading_day(tickers) -> str:
    """The newest daily close yfinance has for any of `tickers`, as YYYY-MM-DD."""
    dates = []
    for ticker in tickers:
        history = yf.Ticker(ticker).history(period="1mo").dropna(subset=["Close"])
        assert not history.empty, f"yfinance returned no prices for {ticker}"
        dates.append(history.index[-1].strftime("%Y-%m-%d"))
    return max(dates)


def test_refresh_prices(driver, wait, base_url, db, hold_position, signed_in):

    # Setup: at least one position is held.
    hold_position(TICKER)

    driver.get(f"{base_url}/holdings")

    # Click "Refresh Prices" and verify it changes to "Syncing…".
    wait.until(EC.element_to_be_clickable(REFRESH_BUTTON)).click()
    wait.until(EC.visibility_of_element_located(SYNCING_BUTTON))

    # Wait for the sync to finish and the button to return.
    WebDriverWait(driver, SYNC_TIMEOUT_S).until(EC.element_to_be_clickable(REFRESH_BUTTON))

    # The most recent trading day, formatted the same way the UI formats it.
    latest = latest_trading_day(held_tickers(db, signed_in["id"]))
    latest_subtitle = driver.execute_script(
        "return new Date(arguments[0] + 'T00:00:00').toLocaleDateString('en-US')", latest
    )
    latest_chart = driver.execute_script(
        "return new Date(arguments[0] + 'T00:00:00')"
        ".toLocaleDateString('en-US', {month: 'short', day: 'numeric'})",
        latest,
    )

    # The subtitle reads "Prices as of <most recent trading day>".
    expected = f"Prices as of {latest_subtitle}"
    try:
        wait.until(EC.text_to_be_present_in_element(SUBTITLE, expected))
    except Exception:
        actual = driver.find_element(*SUBTITLE).text
        raise AssertionError(f"Expected subtitle {expected!r}, got {actual!r}")

    # The graph's last data point is the most recent trading day.
    try:
        wait.until(EC.text_to_be_present_in_element(CHART_END_DATE, latest_chart))
    except Exception:
        actual = driver.find_element(*CHART_END_DATE).text
        raise AssertionError(f"Expected graph to end on {latest_chart!r}, got {actual!r}")
