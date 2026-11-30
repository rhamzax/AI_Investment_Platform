"""
Shared pytest fixtures for the Selenium test scripts.

Both the backend (http://localhost:8000) and the frontend
(http://localhost:3000) must already be running before the tests start.
Set BASE_URL to point at a different frontend, and HEADLESS=1 to run
Chrome without opening a window.

Each test puts the database into the state it needs before it starts
(see the fixtures below), so the tests can run in any order and be re-run.
That needs SUPABASE_URL and SUPABASE_SECRET_KEY, read from the environment
(Jenkins) or from backend/.env (local runs).
"""

import json
import os
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from dotenv import load_dotenv
from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait
from supabase import Client, create_client

REPO_ROOT = Path(__file__).resolve().parent.parent
BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000").rstrip("/")
BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000").rstrip("/")


@pytest.fixture
def base_url() -> str:
    return BASE_URL


# --------------------------------------------------------------------------
# Test data setup. These write to the database directly (not through the UI)
# to put it into each test's precondition state.
# --------------------------------------------------------------------------

@pytest.fixture(scope="session")
def db() -> Client:
    # Doesn't override variables that are already set (Jenkins credentials).
    load_dotenv(REPO_ROOT / "backend" / ".env")
    return create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SECRET_KEY"])


def held_tickers(db: Client) -> set[str]:
    return {row["ticker"] for row in db.table("positions").select("ticker").execute().data}


def remove_positions(db: Client, ticker: str) -> None:
    db.table("positions").delete().eq("ticker", ticker).execute()


def clear_theses(db: Client, ticker: str) -> None:
    # Memos reference theses, so they go first.
    db.table("memos").delete().eq("ticker", ticker).execute()
    db.table("theses").delete().eq("ticker", ticker).execute()


@pytest.fixture
def hold_position(db):
    """
    hold_position(ticker) makes sure the ticker is on the holdings page.
    Adds it through the backend (which also fetches its prices) if needed,
    and removes it again after the test if it was added here.
    """
    added: list[str] = []

    def _hold(ticker: str) -> None:
        if ticker in held_tickers(db):
            return
        request = urllib.request.Request(
            f"{BACKEND_URL}/positions",
            data=json.dumps({"ticker": ticker, "shares": 1, "cost_basis": 100}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            added.append(json.load(response)["id"])

    yield _hold
    for position_id in added:
        db.table("positions").delete().eq("id", position_id).execute()


@pytest.fixture
def seed_thesis(db):
    """
    seed_thesis(ticker) inserts a placeholder thesis (bull, bear and judge
    memo) so the ticker page has one to show, without a slow LLM run.
    The placeholder rows are deleted after the test.
    """
    memo_ids: list[str] = []
    thesis_ids: list[str] = []

    def _seed(ticker: str) -> None:
        run_id = str(uuid.uuid4())
        text = f"Placeholder {{}} thesis for {ticker} seeded by the Selenium test setup."
        theses = db.table("theses").insert([
            {"ticker": ticker, "run_id": run_id, "stance": stance, "thesis": text.format(stance), "key_points": []}
            for stance in ("bull", "bear")
        ]).execute().data
        ids = {row["stance"]: row["id"] for row in theses}
        thesis_ids.extend(ids.values())
        memo = db.table("memos").insert({
            "ticker": ticker,
            "run_id": run_id,
            "verdict": "neutral",
            "confidence": 0.5,
            "summary": text.format("summary"),
            "bull_thesis_id": ids["bull"],
            "bear_thesis_id": ids["bear"],
            # Backdated so the page's "new memo since my click" check (browser
            # clock) can't mistake it for the regenerated one on a slow clock.
            "created_at": (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat(),
        }).execute().data
        memo_ids.append(memo[0]["id"])

    yield _seed
    for memo_id in memo_ids:
        db.table("memos").delete().eq("id", memo_id).execute()
    for thesis_id in thesis_ids:
        db.table("theses").delete().eq("id", thesis_id).execute()


@pytest.fixture
def driver():

    """
    A fresh Chrome session per test. Selenium Manager downloads the
    matching chromedriver automatically, so no manual driver setup.
    """

    options = webdriver.ChromeOptions()
    if os.environ.get("HEADLESS") == "1":
        options.add_argument("--headless=new")
        # CI (Jenkins) runs Chrome as the LocalSystem service account, where
        # Chrome's sandbox can't be set up and page loads hang forever.
        # Safe here because the browser only visits localhost.
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1400,1000")

    drv = webdriver.Chrome(options=options)
    # Fail a stuck page load after 30s instead of hanging ~5 min per test.
    drv.set_page_load_timeout(30)

    # driver.get() returns once the HTML loads, but React attaches click
    # handlers a moment later (hydration). Clicks before then are silently
    # lost, so every page load also waits until React has taken over.
    load_page = drv.get

    def get_and_wait_for_react(url):
        load_page(url)
        WebDriverWait(drv, 15).until(lambda d: d.execute_script(HYDRATED_JS))

    drv.get = get_and_wait_for_react
    yield drv
    drv.quit()


# True once React has attached its props to every button and link on the page.
HYDRATED_JS = """
const els = [...document.querySelectorAll('button, a')];
return els.length > 0 && els.every(el => Object.keys(el).some(k => k.startsWith('__reactProps')));
"""


SCREENSHOT_DIR = Path(__file__).resolve().parent.parent / "logs"


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    # Save a screenshot of the browser when a test fails, so CI failures
    # show what the page looked like (Jenkins archives logs/).
    report = (yield).get_result()
    drv = item.funcargs.get("driver")
    if report.when == "call" and report.failed and drv is not None:
        SCREENSHOT_DIR.mkdir(exist_ok=True)
        try:
            drv.save_screenshot(str(SCREENSHOT_DIR / f"{item.name}.png"))
        except Exception:
            pass


@pytest.fixture
def wait(driver) -> WebDriverWait:

    # Default 15s wait for normal page interactions.
    return WebDriverWait(driver, 15)
