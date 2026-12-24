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
import re
import time
import urllib.request
import uuid
import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode, urlparse

import pytest
from dotenv import load_dotenv
from postgrest.exceptions import APIError
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from supabase import Client, create_client

REPO_ROOT = Path(__file__).resolve().parent.parent
BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000").rstrip("/")
BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000").rstrip("/")
ALLOWED_KEY = pytest.StashKey[list]()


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
    load_dotenv(REPO_ROOT / "ai_investment_platform" / ".env.local")
    return create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SECRET_KEY"])


def _positions(db: Client, columns: str, ticker: str | None, user_id: str | None) -> list[dict]:
    def run(by_user: bool) -> list[dict]:
        query = db.table("positions").select(columns)
        if ticker:
            query = query.eq("ticker", ticker)
        if by_user:
            query = query.eq("user_id", user_id)
        return query.execute().data

    if not user_id:
        return run(False)
    try:
        return run(True)
    except APIError as error:
        # Before migration 001 there is no user_id column and the table is
        # shared, so look at every row: that only makes the tests more careful.
        if "user_id" not in str(error):
            raise
        return run(False)


def held_tickers(db: Client, user_id: str | None = None) -> set[str]:
    return {row["ticker"] for row in _positions(db, "ticker", None, user_id)}


def position_ids(db: Client, ticker: str, user_id: str | None = None) -> set[str]:
    return {row["id"] for row in _positions(db, "id", ticker, user_id)}


def delete_positions(db: Client, ids) -> None:
    # Only ever by id, and only ids a test created itself.
    for position_id in ids:
        db.table("positions").delete().eq("id", position_id).execute()


@pytest.fixture
def claim_research(db):
    """
    claim_research(ticker) skips the test if the ticker already has any thesis
    or memo, because those tables are shared and have no user_id, so the test
    could not tell its own rows from real ones. After the test it deletes the
    rows that now exist for the ticker: all were created during the test.
    """
    claimed: list[str] = []

    def _claim(ticker: str) -> None:
        for table in ("memos", "theses"):
            if db.table(table).select("id").eq("ticker", ticker).limit(1).execute().data:
                pytest.skip(f"{ticker} already has research in {table}; not deleting shared rows")
        claimed.append(ticker)

    yield _claim
    for ticker in claimed:
        # Memos reference theses, so they go first.
        for table in ("memos", "theses"):
            for row in db.table(table).select("id").eq("ticker", ticker).execute().data:
                db.table(table).delete().eq("id", row["id"]).execute()


# --------------------------------------------------------------------------
# The test account. Created once per session through the admin API (secret
# key) and deleted at the end, even if tests fail. The shared `db` client must
# never sign in: that would replace its secret key with the user's token.
# --------------------------------------------------------------------------

TEST_EMAIL = "selenium-owner@agentum.test"


@pytest.fixture(scope="session")
def test_user(db):
    """The test account has no password: it signs in with an admin-made link (see sign_in)."""
    attributes = {"email_confirm": True, "app_metadata": {"is_owner": True}}

    existing, page = None, 1
    while existing is None:
        users = db.auth.admin.list_users(page=page, per_page=200)
        existing = next((u for u in users if (u.email or "").lower() == TEST_EMAIL), None)
        if len(users) < 200:
            break
        page += 1

    if existing:
        # Left over from a crashed run (it may still have an old password): start clean.
        db.auth.admin.delete_user(existing.id)
    user = db.auth.admin.create_user({"email": TEST_EMAIL, **attributes}).user
    try:
        yield {"id": user.id, "email": TEST_EMAIL}
    finally:
        db.auth.admin.delete_user(user.id)


# Link types for /auth/confirm, best first. design/M0-20.md 6 says to check that
# type=email accepts a magiclink hash; if it is refused, "magiclink" is used
# for the rest of the run and a warning says so.
OTP_TYPES = ["email", "magiclink"]


def make_link(db, email: str):
    """
    An admin-generated sign-in token and 6-digit code. generate_link sends no
    email. A user has one live magic-link token, so a new one replaces the last:
    do not run two sign-ins for the same account at once (no pytest-xdist).
    """
    for attempt in range(3):
        try:
            return db.auth.admin.generate_link({"type": "magiclink", "email": email}).properties
        except Exception as error:  # the auth library's error class is named differently across versions
            if getattr(error, "status", None) != 429 or attempt == 2:
                raise
            time.sleep(21)  # Supabase's per-address limit on new links
    raise AssertionError("unreachable")


def make_link_hash(db, email: str) -> str:
    return make_link(db, email).hashed_token


# Runs before any page script. Only a POST to /auth/v1/otp (the request that
# would send a real email) is answered here; everything else, above all
# /auth/v1/verify, goes to Supabase.
STUB_OTP_JS = """
if (!window.__otpStub) {
  window.__otpStub = true;
  const realFetch = window.fetch;
  window.__otpCalls = [];
  window.fetch = function (input, init) {
    const url = String(input && input.url ? input.url : input);
    const method = String((init && init.method) || (input && input.method) || 'GET').toUpperCase();
    if (method === 'POST' && new URL(url, location.href).pathname.endsWith('/auth/v1/otp')) {
      window.__otpCalls.push(url);
      return Promise.resolve(new Response('{}', { status: 200, headers: { 'Content-Type': 'application/json' } }));
    }
    return realFetch.apply(this, arguments);
  };
}
"""


def install_otp_stub(driver) -> None:
    """Call before the page loads. The blocked URL is the second lock: if the stub were missed, the browser refuses the request."""
    if getattr(driver, "otp_stub_installed", False):
        return
    driver.execute_cdp_cmd("Network.enable", {})
    driver.execute_cdp_cmd("Network.setBlockedURLs", {"urls": ["*/auth/v1/otp*"]})
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": STUB_OTP_JS})
    driver.otp_stub_installed = True


def _use_other_type(refused: str) -> None:
    warnings.warn(f"/auth/confirm refused type={refused}; using type={OTP_TYPES[1]} for the rest of the run")
    OTP_TYPES.reverse()


def sign_in(driver, wait, base_url: str, db, user: dict, next_path: str = "/") -> None:
    """
    Signs the browser in through the real code form, then answers the "Log in
    faster next time" step with "Not now" (M0-16). Ends away from /login.
    """
    enter_code(driver, wait, base_url, db, user, next_path)
    wait.until(lambda d: not signing_in(d) or d.find_elements(*NOT_NOW_BUTTON))
    if signing_in(driver):
        wait.until(lambda d: any(e.is_displayed() for e in d.find_elements(*NOT_NOW_BUTTON)))
        driver.find_element(*NOT_NOW_BUTTON).click()
    wait.until(lambda d: not signing_in(d))


def enter_code(driver, wait, base_url: str, db, user: dict, next_path: str = "/") -> None:
    """
    Types an admin-made 6-digit code into the real form and stops there (the
    page may show the save-a-passkey step). The "send a code" request is
    stubbed (see STUB_OTP_JS), so no email is sent. Never prints the code.
    """
    install_otp_stub(driver)
    code = make_link(db, user["email"]).email_otp
    assert code, "generate_link returned no email_otp"
    driver.get(f"{base_url}/login" + (f"?{urlencode({'next': next_path})}" if next_path != "/" else ""))
    wait.until(lambda d: d.find_elements(*EMAIL_INPUT))
    driver.find_element(*EMAIL_INPUT).send_keys(user["email"])
    driver.find_element(*EMAIL_CODE_BUTTON).click()
    wait.until(lambda d: d.find_elements(*CODE_INPUT))
    assert driver.execute_script("return (window.__otpCalls || []).length") >= 1, "the code request was not stubbed"
    driver.find_element(*CODE_INPUT).send_keys(code)
    def moved_on(d) -> bool:
        return not signing_in(d) or any(e.is_displayed() for e in d.find_elements(*NOT_NOW_BUTTON))

    try:
        WebDriverWait(driver, 4).until(moved_on)
    except Exception:  # the form may need Enter; if it auto-submitted we already moved on
        if not moved_on(driver):
            driver.find_element(*CODE_INPUT).send_keys(Keys.ENTER)
    wait.until(moved_on)


def access_token(db, user: dict) -> str:
    """A fresh link, verified on a separate client. Never signs in on `db`."""
    key = os.environ.get("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY") or os.environ.get("SUPABASE_PUBLISHABLE_KEY")
    if not key:
        raise RuntimeError("Set NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY or SUPABASE_PUBLISHABLE_KEY")
    last = None
    for _ in range(2):
        otp_type = OTP_TYPES[0]
        client = create_client(os.environ["SUPABASE_URL"], key)
        try:
            return client.auth.verify_otp(
                {"token_hash": make_link_hash(db, user["email"]), "type": otp_type}
            ).session.access_token
        except Exception as error:  # a refused type; anything else fails again on the second round
            last = error
            _use_other_type(otp_type)
    raise RuntimeError("Neither type=email nor type=magiclink verified the test account's link") from last


def frontend_env(name: str) -> str:
    """A frontend setting, from the environment or ai_investment_platform/.env.local. May differ from the running server's."""
    load_dotenv(REPO_ROOT / "ai_investment_platform" / ".env.local")
    return os.environ.get(name, "")


# Login page controls: found by type, autocomplete and wording from the M0-20 interface.
EMAIL_INPUT = (By.CSS_SELECTOR, "input[type='email']")
CODE_INPUT = (By.CSS_SELECTOR, "input[autocomplete='one-time-code']")


def button_with_text(text: str):
    return (By.XPATH, f"//*[self::button or self::a][contains(normalize-space(.), '{text}')]")


GOOGLE_BUTTON = button_with_text("Continue with Google")
APPLE_BUTTON = button_with_text("Continue with Apple")
EMAIL_CODE_BUTTON = button_with_text("Email me a code")
PASSKEY_LOGIN_BUTTON = button_with_text("Log in with a passkey")
SAVE_PASSKEY_BUTTON = button_with_text("Save a passkey")
NOT_NOW_BUTTON = button_with_text("Not now")
# Matches "Sign out", "sign-out", "SIGNOUT" ... in the text or the aria-label.
SIGN_OUT_BUTTON = (
    By.XPATH,
    "//button[contains(translate(concat(normalize-space(.), ' ', @aria-label),"
    " 'ABCDEFGHIJKLMNOPQRSTUVWXYZ -', 'abcdefghijklmnopqrstuvwxyz'), 'signout')]",
)


def path_of(driver) -> str:
    return urlparse(driver.current_url).path.rstrip("/") or "/"


def signing_in(driver) -> bool:
    """On the sign-in page or its save-a-passkey step (/login/passkey)."""
    return path_of(driver) in ("/login", "/login/passkey")


@pytest.fixture
def signed_in(driver, wait, base_url, db, test_user) -> dict:
    """Signs the driver in as the test account (admin link through /auth/confirm)."""
    sign_in(driver, wait, base_url, db, test_user)
    return test_user


@pytest.fixture
def hold_position(db, test_user):
    """
    hold_position(ticker) makes sure the ticker is on the test account's
    holdings page. Adds it through the backend (which also fetches its
    prices) if needed, and removes it again after the test by id if it was
    added here.
    """
    added: list[str] = []

    def _hold(ticker: str) -> None:
        if ticker in held_tickers(db, test_user["id"]):
            return
        request = urllib.request.Request(
            f"{BACKEND_URL}/positions",
            data=json.dumps({"ticker": ticker, "shares": 1, "cost_basis": 100}).encode(),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {access_token(db, test_user)}",
            },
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

    # Chrome keeps the console (console.error, uncaught exceptions, failed
    # requests) so the browser_errors_check fixture below can read it.
    options.set_capability("goog:loggingPrefs", {"browser": "ALL"})

    drv = webdriver.Chrome(options=options)
    drv.severe_log = []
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


def collect_severe(drv) -> list[str]:
    """Moves new SEVERE console entries (errors and uncaught exceptions) into drv.severe_log."""
    drv.severe_log += [
        f"{entry.get('source', '')}: {entry['message']}"
        for entry in drv.get_log("browser")
        if entry["level"] == "SEVERE"
    ]
    return drv.severe_log


@pytest.fixture
def allow_browser_error(request):
    """
    allow_browser_error(pattern, reason) lets ONE kind of console error through
    in this test. pattern is a regex searched in the message: make it name the
    URL and status. reason is required and says why the error is expected.
    Never pass a pattern like ".*" or "status of 4".
    """
    allowed: list[re.Pattern] = request.node.stash.setdefault(ALLOWED_KEY, [])

    def _allow(pattern: str, reason: str) -> None:
        assert reason.strip(), "say why this browser error is expected"
        assert len(pattern) >= 12 and pattern.strip(".*") , "pattern too broad"
        allowed.append(re.compile(pattern))

    return _allow


@pytest.fixture(autouse=True)
def browser_errors_check(request):
    """After every Selenium test: any SEVERE console entry fails the test and is printed."""
    if "driver" not in request.fixturenames:
        yield
        return
    drv = request.getfixturevalue("driver")  # set up first, so quit last
    yield
    allowed = request.node.stash.get(ALLOWED_KEY, [])
    unexpected = [m for m in collect_severe(drv) if not any(p.search(m) for p in allowed)]
    if unexpected:
        save_screenshot(drv, request.node.name + "-console")
        pytest.fail("Browser console errors:\n" + "\n".join(unexpected), pytrace=False)


SCREENSHOT_DIR = Path(__file__).resolve().parent.parent / "logs"


def save_screenshot(drv, name: str) -> None:
    # Test ids like test_x[phone-390-/ticker/<ticker>] hold characters Windows
    # file names refuse, so keep only safe ones.
    SCREENSHOT_DIR.mkdir(exist_ok=True)
    try:
        drv.save_screenshot(str(SCREENSHOT_DIR / (re.sub(r"[^\w.-]+", "_", name) + ".png")))
    except Exception:
        pass


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    # Save a screenshot of the browser when a test fails, so CI failures
    # show what the page looked like (Jenkins archives logs/).
    report = (yield).get_result()
    drv = item.funcargs.get("driver")
    if report.when == "call" and report.failed and drv is not None:
        save_screenshot(drv, item.name)


@pytest.fixture
def wait(driver) -> WebDriverWait:

    # Default 15s wait for normal page interactions.
    return WebDriverWait(driver, 15)
