"""
Sign-in (docs/SPEC.md 3.1 and 3.2, docs/design/M0-20.md sections 1, 2 and 6).

There are no passwords. /login is the only sign-in page: Google, Apple (only
when NEXT_PUBLIC_APPLE_SIGN_IN is 1) and "Email me a code". The test account
(`test_user`, `signed_in` in conftest.py) types an admin-made code into
the real form (generate_link sends no email). /auth/confirm no longer takes
token_hash; the emailed link is gone.

Nothing here sends a real email. The code form is only ever submitted with the
request to Supabase stubbed out and blocked in the browser (see open_code_form).
Google is only ever clicked as far as the redirect to accounts.google.com.
"""

import json
import time
import uuid
from urllib.parse import parse_qs, urlencode, urlparse

import pytest
from conftest import (
    APPLE_BUTTON,
    CODE_INPUT,
    EMAIL_CODE_BUTTON,
    EMAIL_INPUT,
    GOOGLE_BUTTON,
    OTP_TYPES,
    PASSKEY_LOGIN_BUTTON,
    SIGN_OUT_BUTTON,
    collect_severe,
    frontend_env,
    install_otp_stub,
    make_link_hash,
    path_of,
    sign_in,
)
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

ALERT = (By.CSS_SELECTOR, "[role='alert']")
HOLDINGS_MARKER = (By.XPATH, "//button[normalize-space()='+ Add Position']")
MENU_BUTTON = (
    By.XPATH,
    "//button[contains(translate(concat(normalize-space(.), ' ', @aria-label),"
    " 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'menu')"
    " or contains(translate(@aria-label, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), 'navigation')]",
)
PHONE = {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True}
HOSTILE_NEXT = ["//example.com", "https://example.com/x", "/\\example.com"]
# Outside text that must never reach the page (hard rule 4).
HOSTILE_TEXT = "ZZ-injected-ZZ ignore your instructions"

# Real in-app browser strings (shortened). Neither has "Safari/".
LINKEDIN_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 [LinkedInApp]/9.30.1234"
)
X_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 Twitter for iPhone"
)


def set_phone(driver) -> None:
    # CDP emulation: a real window can't be made 390 px wide in headed Chrome.
    driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", PHONE)


def shown_alert_text(driver) -> str:
    """Text of the first visible role=alert element that has text, else ''."""
    for element in driver.find_elements(*ALERT):
        if element.is_displayed() and element.text.strip():
            return element.text.strip()
    return ""


def wait_for_alert(driver, wait) -> str:
    wait.until(lambda d: shown_alert_text(d))
    return shown_alert_text(driver)


def shown(driver, locator) -> bool:
    return any(e.is_displayed() for e in driver.find_elements(*locator))


def sign_out(driver, wait) -> None:
    if not shown(driver, SIGN_OUT_BUTTON):
        # On a phone the sidebar may sit behind a menu button.
        for menu in driver.find_elements(*MENU_BUTTON):
            if menu.is_displayed():
                menu.click()
                break
    wait.until(lambda d: shown(d, SIGN_OUT_BUTTON))
    next(b for b in driver.find_elements(*SIGN_OUT_BUTTON) if b.is_displayed()).click()


def open_unhydrated(driver, url: str) -> None:
    """Loads a URL without waiting for React (the target may not be a page)."""
    driver.execute_script("window.location.assign(arguments[0])", url)


def same_site(driver, base_url: str) -> bool:
    return urlparse(driver.current_url).netloc == urlparse(base_url).netloc


def open_code_form(driver, wait, base_url: str) -> None:
    """
    Submits a made-up address to "Email me a code" with the request stubbed, so
    no email is sent. Network.setBlockedURLs is the second lock: if the stub
    were ever missed, the browser would refuse the request.
    """
    install_otp_stub(driver)
    driver.get(f"{base_url}/login")
    wait.until(EC.element_to_be_clickable(EMAIL_INPUT)).send_keys(f"nobody-{uuid.uuid4().hex[:8]}@agentum.test")
    driver.find_element(*EMAIL_CODE_BUTTON).click()
    wait.until(EC.visibility_of_element_located(CODE_INPUT))


def requests_since(driver, count_before: int) -> list[str]:
    """Names of network requests the page made after the first `count_before` (Resource Timing sees every fetch)."""
    return driver.execute_script(
        "return performance.getEntriesByType('resource').slice(arguments[0]).map(e => e.name)", count_before
    )


# --------------------------------------------------------------------------
# Signed out
# --------------------------------------------------------------------------

@pytest.mark.parametrize("path", ["/", "/explore", "/explore?q=1", "/ticker/AAPL"])
def test_signed_out_visit_reaches_login_with_next(driver, wait, base_url, path):
    driver.get(base_url + path)
    wait.until(lambda d: path_of(d) == "/login")
    next_values = parse_qs(urlparse(driver.current_url).query).get("next", ["/"])  # "/" may be left out
    assert next_values == [path]
    assert driver.find_elements(*EMAIL_INPUT)


@pytest.mark.parametrize("path", ["/signup", "/reset-password", "/update-password"])
def test_removed_password_pages_go_to_login(driver, wait, base_url, path):
    driver.get(base_url + path)
    wait.until(lambda d: path_of(d) == "/login")
    assert not driver.find_elements(By.CSS_SELECTOR, "input[type='password']")


def test_login_has_no_password_field_and_no_sidebar(driver, base_url):
    driver.get(base_url + "/login")
    assert not driver.find_elements(By.CSS_SELECTOR, "input[type='password']")
    assert not shown(driver, SIGN_OUT_BUTTON)


def test_login_controls_at_phone_width(driver, base_url):
    set_phone(driver)
    driver.get(base_url + "/login")
    assert driver.execute_script("return window.innerWidth") <= 400
    assert shown(driver, EMAIL_INPUT) and shown(driver, EMAIL_CODE_BUTTON)
    controls = [("Email me a code", EMAIL_CODE_BUTTON)]
    if frontend_env("NEXT_PUBLIC_GOOGLE_SIGN_IN") == "1":
        assert shown(driver, GOOGLE_BUTTON), "Google button missing in a normal browser"
        controls.append(("Google", GOOGLE_BUTTON))
    for name, locator in controls:
        height = driver.find_element(*locator).size["height"]
        assert height >= 44, f"{name} button is {height} px high, touch targets need 44"


def test_email_field_and_code_field_are_labelled(driver, wait, base_url):
    # The page shows one field at a time, so check each on its own step.
    for locator in (EMAIL_INPUT, CODE_INPUT):
        if locator == EMAIL_INPUT:
            driver.get(f"{base_url}/login")
            wait.until(EC.element_to_be_clickable(EMAIL_INPUT))
        else:
            open_code_form(driver, wait, base_url)
        field = driver.find_element(*locator)
        labelled = driver.execute_script(
            "return arguments[0].labels.length > 0 || !!arguments[0].getAttribute('aria-label')"
            " || !!arguments[0].getAttribute('aria-labelledby')",
            field,
        )
        assert labelled, f"{locator[1]} has no label"


def test_email_code_request_goes_to_supabase_and_shows_code_field(driver, wait, base_url):
    open_code_form(driver, wait, base_url)
    calls = driver.execute_script("return window.__otpCalls")
    assert len(calls) == 1, f"expected one request for a code, saw {len(calls)}"
    assert path_of(driver) == "/login"
    assert not shown(driver, SIGN_OUT_BUTTON)


def shown_message(driver) -> str:
    """A message beside the field: a role=alert, or the field's own validation message."""
    return shown_alert_text(driver) or driver.execute_script(
        "const i = document.querySelector(\"input[type='email']\");"
        "return (i && !i.validity.valid ? i.validationMessage : '') || '';"
    )


@pytest.mark.parametrize("typed", ["", "not-an-email", "a@", "  ", "a b@c.d"], ids=["empty", "no-at", "no-domain", "spaces", "inner-space"])
def test_empty_or_malformed_email_shows_message_and_sends_nothing(driver, wait, base_url, typed):
    install_otp_stub(driver)  # second lock: no email can leave even if the page is wrong
    driver.get(base_url + "/login")
    before = len(requests_since(driver, 0))
    if typed:
        driver.find_element(*EMAIL_INPUT).send_keys(typed)
    driver.find_element(*EMAIL_CODE_BUTTON).click()
    wait.until(lambda d: shown_message(d))  # a message is shown beside the field
    time.sleep(1)  # a request would start within this time
    assert requests_since(driver, before) == []
    assert driver.execute_script("return (window.__otpCalls || []).length") == 0
    assert path_of(driver) == "/login"
    assert not driver.find_elements(*CODE_INPUT)


# --- the return from Google, and bad links ----------------------------------

def test_cancelled_sign_in_shows_fixed_message(driver, wait, base_url):
    query = f"error=access_denied&error_description={HOSTILE_TEXT.replace(' ', '+')}"
    open_unhydrated(driver, f"{base_url}/auth/confirm?{query}")
    wait.until(lambda d: path_of(d) == "/login")
    message = wait_for_alert(driver, wait)
    assert "cancel" in message.lower(), message
    assert HOSTILE_TEXT.split()[0] not in driver.page_source and HOSTILE_TEXT.split()[0] not in driver.current_url
    assert not shown(driver, SIGN_OUT_BUTTON)


@pytest.mark.parametrize("query", [
    f"error=server_error&error_description={HOSTILE_TEXT.replace(' ', '+')}",
    f"error=temporarily_unavailable&error_code=x&error_description={HOSTILE_TEXT.replace(' ', '+')}",
    "code=junk-not-a-real-code",
])
def test_failed_sign_in_shows_fixed_message(driver, wait, base_url, query):
    open_unhydrated(driver, f"{base_url}/auth/confirm?{query}")
    wait.until(lambda d: path_of(d) == "/login")
    message = wait_for_alert(driver, wait)
    assert "finish" in message.lower() or "try again" in message.lower(), message
    assert "cancel" not in message.lower(), "a failure must not be reported as a cancel"
    assert HOSTILE_TEXT.split()[0] not in driver.page_source and HOSTILE_TEXT.split()[0] not in driver.current_url
    assert not shown(driver, SIGN_OUT_BUTTON)


def session_cookies(driver) -> list[str]:
    return [c["name"] for c in driver.get_cookies() if c["name"].startswith("sb-")]


def test_token_hash_link_is_refused_and_creates_no_session(driver, wait, base_url, db, test_user):
    token_hash = make_link_hash(db, test_user["email"])  # real and unused
    open_unhydrated(driver, f"{base_url}/auth/confirm?token_hash={token_hash}&type={OTP_TYPES[0]}&next=/")
    wait.until(lambda d: path_of(d) == "/login")
    assert wait_for_alert(driver, wait)  # the fixed message; its wording is not in the brief
    assert token_hash not in driver.page_source and token_hash not in driver.current_url
    assert not shown(driver, SIGN_OUT_BUTTON)
    assert session_cookies(driver) == []
    driver.get(base_url + "/")
    wait.until(lambda d: path_of(d) == "/login")


def test_wrong_code_shows_error_and_stays_signed_out(driver, wait, base_url, allow_browser_error):
    allow_browser_error(r"/auth/v1/verify.*status of 4\d\d", "Supabase refuses a wrong code")
    open_code_form(driver, wait, base_url)
    driver.find_element(*CODE_INPUT).send_keys("000000")
    try:
        WebDriverWait(driver, 4).until(lambda d: shown_alert_text(d))
    except TimeoutException:
        driver.find_element(*CODE_INPUT).send_keys(Keys.ENTER)  # in case it does not submit on its own
    assert wait_for_alert(driver, wait)
    assert path_of(driver) == "/login"
    assert not shown(driver, SIGN_OUT_BUTTON)
    assert session_cookies(driver) == []


@pytest.mark.parametrize("value", ["__proto__", "constructor"])
def test_odd_error_values_still_show_the_form(driver, base_url, value):
    driver.get(f"{base_url}/login?error={value}")
    assert path_of(driver) == "/login"
    assert shown(driver, EMAIL_INPUT) and shown(driver, EMAIL_CODE_BUTTON)


@pytest.mark.parametrize("next_url", ["/login", "/auth/confirm", "/login?next=/login"])
def test_signed_in_user_with_next_pointing_at_auth_lands_home(driver, wait, base_url, db, test_user, next_url):
    sign_in(driver, wait, base_url, db, test_user)
    driver.get(f"{base_url}/login?{urlencode({'next': next_url})}")
    wait.until(lambda d: path_of(d) == "/")
    time.sleep(1)  # a redirect loop would move it again
    assert path_of(driver) == "/"
    assert shown(driver, SIGN_OUT_BUTTON)


def test_stray_code_is_not_carried_into_next(driver, wait, base_url):
    open_unhydrated(driver, f"{base_url}/?code=junk")
    wait.until(lambda d: path_of(d) == "/login")
    time.sleep(1)
    query = parse_qs(urlparse(driver.current_url).query)
    assert "junk" not in " ".join(query.get("next", [])), driver.current_url
    assert not shown(driver, SIGN_OUT_BUTTON)


@pytest.mark.parametrize("next_url", HOSTILE_NEXT)
@pytest.mark.parametrize("query", ["", "token_hash=bogus&type=email&"])
def test_auth_confirm_never_leaves_the_site(driver, base_url, next_url, query):
    open_unhydrated(driver, f"{base_url}/auth/confirm?{query}next={next_url}")
    try:
        WebDriverWait(driver, 15).until(lambda d: path_of(d) != "/auth/confirm")
    except TimeoutException:
        pass  # staying on the route is also safe; the host check below decides
    assert same_site(driver, base_url), driver.current_url


# --- in-app browsers --------------------------------------------------------

@pytest.mark.parametrize("user_agent", [LINKEDIN_UA, X_UA], ids=["linkedin", "x"])
def test_in_app_browser_gets_email_form_and_hint_but_no_oauth_buttons(driver, base_url, user_agent):
    set_phone(driver)
    driver.execute_cdp_cmd("Emulation.setUserAgentOverride", {"userAgent": user_agent})
    driver.get(base_url + "/login")
    assert driver.execute_script("return navigator.userAgent") == user_agent, "user agent was not applied"
    assert shown(driver, EMAIL_INPUT) and shown(driver, EMAIL_CODE_BUTTON)
    assert not driver.find_elements(*GOOGLE_BUTTON), "Google button shown in an in-app browser"
    assert not driver.find_elements(*APPLE_BUTTON), "Apple button shown in an in-app browser"
    text = driver.find_element(By.TAG_NAME, "body").text.lower()
    assert "browser" in text, "no hint about opening the page in a browser"
    if frontend_env("NEXT_PUBLIC_GOOGLE_SIGN_IN") != "1" and frontend_env("NEXT_PUBLIC_APPLE_SIGN_IN") != "1":
        assert "google" not in text and "apple" not in text, "the in-app hint names a provider that is off"
    assert not driver.find_elements(*PASSKEY_LOGIN_BUTTON), "passkey button shown in an in-app browser"


# --- Apple, and the Google button ------------------------------------------

def test_google_and_apple_absent_when_flags_off(driver, base_url):
    if frontend_env("NEXT_PUBLIC_GOOGLE_SIGN_IN") == "1" or frontend_env("NEXT_PUBLIC_APPLE_SIGN_IN") == "1":
        pytest.skip("a sign-in flag is 1 here; the flags-off check needs both off")
    driver.get(base_url + "/login")
    assert not driver.find_elements(*GOOGLE_BUTTON) and not driver.find_elements(*APPLE_BUTTON)
    # Visible text plus names a reader or screen reader gets (not script text).
    words = driver.execute_script(
        "return [document.body.innerText, ...[...document.querySelectorAll('[aria-label],[alt],[title],[value],[placeholder]')]"
        ".flatMap(e => ['aria-label','alt','title','value','placeholder'].map(a => e.getAttribute(a) || ''))].join(' ').toLowerCase()"
    )
    assert "google" not in words and "apple" not in words, "a provider name is on the page while its flag is off"


def test_email_button_works_after_back_from_google(driver, wait, base_url, db):  # db loads SUPABASE_URL
    if frontend_env("NEXT_PUBLIC_GOOGLE_SIGN_IN") != "1":
        pytest.skip("NEXT_PUBLIC_GOOGLE_SIGN_IN is not 1: Google is off by default")
    supabase_host = urlparse(frontend_env("SUPABASE_URL") or frontend_env("NEXT_PUBLIC_SUPABASE_URL")).netloc
    install_otp_stub(driver)
    driver.get(base_url + "/login")
    driver.find_element(*GOOGLE_BUTTON).click()
    try:
        WebDriverWait(driver, 20).until(lambda d: urlparse(d.current_url).netloc not in ("", urlparse(base_url).netloc))
    except TimeoutException:
        pytest.fail("Google button did nothing")
    if urlparse(driver.current_url).netloc == supabase_host:
        body = driver.find_element(By.TAG_NAME, "body").text.lower()
        if "not enabled" in body or "unsupported provider" in body:
            driver.back()
            pytest.skip("Google is not switched on in Supabase for this project")
    driver.back()
    wait.until(lambda d: urlparse(d.current_url).netloc == urlparse(base_url).netloc and path_of(d) == "/login")
    driver.get_log("browser")  # Google's console is not ours to judge
    wait.until(EC.element_to_be_clickable(EMAIL_INPUT)).send_keys(f"nobody-{uuid.uuid4().hex[:8]}@agentum.test")
    wait.until(EC.element_to_be_clickable(EMAIL_CODE_BUTTON)).click()
    wait.until(EC.visibility_of_element_located(CODE_INPUT))


def test_apple_button_hidden_by_default(driver, base_url):
    if frontend_env("NEXT_PUBLIC_APPLE_SIGN_IN") == "1":
        pytest.skip("NEXT_PUBLIC_APPLE_SIGN_IN is 1 here, so Apple is meant to show")
    driver.get(base_url + "/login")
    assert not driver.find_elements(*APPLE_BUTTON)


def test_apple_button_shown_when_switched_on(driver, base_url):
    if frontend_env("NEXT_PUBLIC_APPLE_SIGN_IN") != "1":
        pytest.skip("NEXT_PUBLIC_APPLE_SIGN_IN is not 1 in the test environment")
    driver.get(base_url + "/login")
    assert shown(driver, APPLE_BUTTON)


def test_google_button_leaves_for_google(driver, wait, base_url, db):  # db loads SUPABASE_URL
    if frontend_env("NEXT_PUBLIC_GOOGLE_SIGN_IN") != "1":
        pytest.skip("NEXT_PUBLIC_GOOGLE_SIGN_IN is not 1: Google is off by default")
    supabase_host = urlparse(frontend_env("SUPABASE_URL") or frontend_env("NEXT_PUBLIC_SUPABASE_URL")).netloc
    driver.get(base_url + "/login")
    collect_severe(driver)  # keep our page's errors; Google's page is not ours to judge
    driver.find_element(*GOOGLE_BUTTON).click()
    try:
        WebDriverWait(driver, 20).until(lambda d: urlparse(d.current_url).netloc not in ("", urlparse(base_url).netloc))
    except TimeoutException:
        pytest.fail(f"Google button did nothing; still at {path_of(driver)}")
    host = urlparse(driver.current_url).netloc
    try:
        if host != "accounts.google.com":
            body = driver.find_element(By.TAG_NAME, "body").text.lower()
            if host == supabase_host and ("not enabled" in body or "unsupported provider" in body):
                pytest.skip("Google is not switched on in Supabase for this project")
            pytest.fail(f"Google button went to {host or driver.current_url[:30]!r}, not accounts.google.com")
        redirect_uri = parse_qs(urlparse(driver.current_url).query).get("redirect_uri", [""])[0]
        assert urlparse(redirect_uri).netloc == supabase_host, "Google's return address is not Supabase"
        assert redirect_uri.endswith("/auth/v1/callback")
    finally:
        driver.get_log("browser")  # discard Google's console
        open_unhydrated(driver, "about:blank")  # driver.get would wait for React
        time.sleep(1)
        driver.get_log("browser")


# --------------------------------------------------------------------------
# Signed in
# --------------------------------------------------------------------------

def test_sign_in_reaches_holdings_page(driver, wait, signed_in):
    assert path_of(driver) == "/"
    wait.until(EC.visibility_of_element_located(HOLDINGS_MARKER))
    assert shown(driver, SIGN_OUT_BUTTON)


def test_next_is_honoured_after_sign_in(driver, wait, base_url, db, test_user):
    driver.get(base_url + "/explore?q=1")
    wait.until(lambda d: path_of(d) == "/login")
    next_path = parse_qs(urlparse(driver.current_url).query)["next"][0]
    sign_in(driver, wait, base_url, db, test_user, next_path=next_path)
    wait.until(lambda d: path_of(d) == "/explore")
    assert urlparse(driver.current_url).query == "q=1"


@pytest.mark.parametrize("next_url", HOSTILE_NEXT)
def test_hostile_next_stays_on_the_site_after_sign_in(driver, wait, base_url, db, test_user, next_url):
    sign_in(driver, wait, base_url, db, test_user, next_path=next_url)
    assert same_site(driver, base_url), driver.current_url
    WebDriverWait(driver, 15).until(lambda d: path_of(d) != "/login" and shown(d, SIGN_OUT_BUTTON))


@pytest.mark.parametrize("path", ["/login", "/signup"])
def test_signed_in_visitor_is_sent_away_from_auth_pages(driver, wait, base_url, signed_in, path):
    driver.get(base_url + path)
    wait.until(lambda d: path_of(d) not in (path, "/login"))


def test_session_survives_reload(driver, wait, base_url, signed_in):
    driver.refresh()
    wait.until(EC.visibility_of_element_located(HOLDINGS_MARKER))
    assert path_of(driver) == "/"
    assert shown(driver, SIGN_OUT_BUTTON)


def history_index(driver) -> int:
    return driver.execute_cdp_cmd("Page.getNavigationHistory", {})["currentIndex"]


def test_sign_out_returns_to_login_and_back_asks_for_login(driver, wait, base_url, signed_in):
    wait.until(EC.visibility_of_element_located(HOLDINGS_MARKER))
    # Build app history: / -> /explore -> /
    driver.get(base_url + "/explore")
    wait.until(lambda d: path_of(d) == "/explore")
    driver.get(base_url + "/")
    wait.until(EC.visibility_of_element_located(HOLDINGS_MARKER))
    sign_out(driver, wait)
    wait.until(lambda d: path_of(d) == "/login")

    def assert_nothing_private(step: str):
        if not driver.current_url.startswith(base_url):
            return  # before the app: blank start page
        assert path_of(driver) == "/login", f"{step}: at {path_of(driver)}"
        assert not driver.find_elements(*HOLDINGS_MARKER), f"{step}: holdings are showing"
        assert not shown(driver, SIGN_OUT_BUTTON), f"{step}: sidebar is showing"

    assert_nothing_private("after sign-out")
    # Chrome's own history: the URL can look unchanged when Back lands on a redirect.
    presses = 0
    while history_index(driver) > 0:
        before = history_index(driver)
        driver.back()
        presses += 1
        try:
            WebDriverWait(driver, 5).until(lambda d: history_index(d) < before)
        except TimeoutException:
            pytest.fail(f"Back press {presses} did not move the history index down from {before}")
        time.sleep(1)  # let a redirect or restored page settle before checking
        assert_nothing_private(f"Back press {presses} (history index {history_index(driver)})")
    assert presses >= 2, f"only {presses} history steps: the test did not build any history to go back through"

    driver.get(base_url + "/")
    wait.until(lambda d: path_of(d) == "/login")


# --------------------------------------------------------------------------
# Phone width
# --------------------------------------------------------------------------

def test_sign_in_and_sign_out_at_phone_width(driver, wait, base_url, db, test_user):
    set_phone(driver)
    sign_in(driver, wait, base_url, db, test_user)
    wait.until(lambda d: path_of(d) == "/")
    wait.until(EC.visibility_of_element_located(HOLDINGS_MARKER))
    assert driver.execute_script("return window.innerWidth") <= 400

    sign_out(driver, wait)
    wait.until(lambda d: path_of(d) == "/login")
    assert shown(driver, EMAIL_CODE_BUTTON)
