"""
Login screens (docs/SPEC.md 3.1 and 3.2, docs/design/M0-1.md section 1).

Uses the test account from conftest.py (`test_user`, `signed_in`). Nothing
here submits the sign-up or reset-password forms with a valid address:
Supabase would send real email and has a low hourly limit. Those pages are
only opened, checked for labels and given bad input.
"""

import time
import uuid
from urllib.parse import urlparse

import pytest
from conftest import EMAIL_INPUT, PASSWORD_INPUT, SIGN_OUT_BUTTON, SUBMIT_BUTTON, log_in, path_of
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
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
AUTH_PAGES = ["/login", "/signup", "/reset-password", "/update-password"]

# Counts every fetch and XMLHttpRequest the page makes from now on.
COUNT_REQUESTS_JS = """
window.__requests = [];
const realFetch = window.fetch;
window.fetch = function (...args) { window.__requests.push(String(args[0])); return realFetch.apply(this, args); };
const realOpen = XMLHttpRequest.prototype.open;
XMLHttpRequest.prototype.open = function (m, url) { window.__requests.push(String(url)); return realOpen.apply(this, arguments); };
"""


def shown_alert_text(driver) -> str:
    """Text of the first visible role=alert element that has text, else ''."""
    for element in driver.find_elements(*ALERT):
        if element.is_displayed() and element.text.strip():
            return element.text.strip()
    return ""


def wait_for_alert(driver, wait) -> str:
    wait.until(lambda d: shown_alert_text(d))
    return shown_alert_text(driver)


def sign_out(driver, wait) -> None:
    buttons = [b for b in driver.find_elements(*SIGN_OUT_BUTTON) if b.is_displayed()]
    if not buttons:
        # On a phone the sidebar may sit behind a menu button.
        for menu in driver.find_elements(*MENU_BUTTON):
            if menu.is_displayed():
                menu.click()
                break
    wait.until(lambda d: any(b.is_displayed() for b in d.find_elements(*SIGN_OUT_BUTTON)))
    next(b for b in driver.find_elements(*SIGN_OUT_BUTTON) if b.is_displayed()).click()


def sign_out_visible(driver) -> bool:
    return any(b.is_displayed() for b in driver.find_elements(*SIGN_OUT_BUTTON))


def open_unhydrated(driver, url: str) -> None:
    """Loads a URL without waiting for React (the target may not be a page)."""
    driver.execute_script("window.location.assign(arguments[0])", url)


# --------------------------------------------------------------------------
# Signed out
# --------------------------------------------------------------------------

@pytest.mark.parametrize("path", ["/", "/explore", "/ticker/AAPL"])
def test_signed_out_visit_reaches_login(driver, wait, base_url, path):
    driver.get(base_url + path)
    wait.until(lambda d: path_of(d) == "/login")
    assert driver.find_elements(*EMAIL_INPUT) and driver.find_elements(*PASSWORD_INPUT)


WRONG_LOGIN_400 = r"/auth/v1/token\?grant_type=password.*status of 400"
WRONG_LOGIN_REASON = "Supabase answers 400 to a wrong email or password, and this test sends one on purpose"


def test_wrong_password_shows_error_and_stays(driver, wait, base_url, test_user, allow_browser_error):
    allow_browser_error(WRONG_LOGIN_400, WRONG_LOGIN_REASON)
    log_in(driver, wait, base_url, test_user["email"], "not-the-password-" + uuid.uuid4().hex)
    assert wait_for_alert(driver, wait)
    assert path_of(driver) == "/login"
    assert not sign_out_visible(driver)


def test_unknown_email_error_matches_wrong_password(driver, wait, base_url, test_user, allow_browser_error):
    allow_browser_error(WRONG_LOGIN_400, WRONG_LOGIN_REASON)
    log_in(driver, wait, base_url, test_user["email"], "not-the-password-" + uuid.uuid4().hex)
    wrong_password = wait_for_alert(driver, wait)

    log_in(driver, wait, base_url, f"nobody-{uuid.uuid4().hex}@agentum.test", "not-the-password-" + uuid.uuid4().hex)
    unknown_email = wait_for_alert(driver, wait)

    assert path_of(driver) == "/login"
    assert unknown_email == wrong_password, (
        f"Unknown email says {unknown_email!r} but wrong password says {wrong_password!r}"
    )


def test_auth_pages_have_no_sidebar(driver, base_url):
    for path in AUTH_PAGES:
        driver.get(base_url + path)
        assert not sign_out_visible(driver), f"{path} shows the sidebar's sign-out button"


@pytest.mark.parametrize("path", ["/login", "/signup", "/reset-password"])
def test_auth_pages_open_and_fields_are_labelled(driver, base_url, path):
    driver.get(base_url + path)
    assert path_of(driver) == path
    fields = driver.find_elements(By.CSS_SELECTOR, "form input:not([type='hidden'])")
    assert driver.find_elements(*EMAIL_INPUT), f"{path} has no email field"
    assert driver.find_elements(*SUBMIT_BUTTON), f"{path} has no submit button"
    for field in fields:
        labelled = driver.execute_script(
            "return arguments[0].labels.length > 0 || !!arguments[0].getAttribute('aria-label')"
            " || !!arguments[0].getAttribute('aria-labelledby')",
            field,
        )
        assert labelled, f"{path}: input {field.get_attribute('type')!r} has no label"
    if path == "/login":
        assert driver.find_elements(*PASSWORD_INPUT)
    if path == "/signup":
        assert driver.find_elements(By.CSS_SELECTOR, "input[autocomplete='new-password']")


def test_update_password_page_does_not_show_sidebar(driver, base_url):
    # Signed out with no recovery link: the page may open or send us to /login.
    driver.get(base_url + "/update-password")
    assert path_of(driver) in ("/update-password", "/login")
    for field in driver.find_elements(By.CSS_SELECTOR, "input[autocomplete='new-password']"):
        assert driver.execute_script("return arguments[0].labels.length > 0", field), "unlabelled new-password field"


@pytest.mark.parametrize("path", ["/login", "/signup", "/reset-password"])
def test_empty_form_sends_nothing(driver, base_url, path):
    driver.get(base_url + path)
    driver.execute_script(COUNT_REQUESTS_JS)
    driver.find_element(*SUBMIT_BUTTON).click()
    time.sleep(1.5)  # a request would start within this time
    assert driver.execute_script("return window.__requests") == []
    assert path_of(driver) == path
    assert "check your email" not in driver.page_source.lower()


@pytest.mark.parametrize("path", ["/login", "/signup", "/reset-password"])
def test_malformed_email_sends_nothing(driver, base_url, path):
    driver.get(base_url + path)
    driver.execute_script(COUNT_REQUESTS_JS)
    driver.find_element(*EMAIL_INPUT).send_keys("not-an-email")
    for field in driver.find_elements(By.CSS_SELECTOR, "input[type='password']"):
        field.send_keys("Some-password-123")
    driver.find_element(*SUBMIT_BUTTON).click()
    time.sleep(1.5)
    assert driver.execute_script("return window.__requests") == []
    assert path_of(driver) == path
    assert "check your email" not in driver.page_source.lower()


@pytest.mark.parametrize("next_url", ["//example.com", "https://example.com/x", "/\\example.com"])
@pytest.mark.parametrize("query", ["", "token_hash=bogus&type=email&"])
def test_auth_confirm_never_leaves_the_site(driver, base_url, next_url, query):
    open_unhydrated(driver, f"{base_url}/auth/confirm?{query}next={next_url}")
    try:
        WebDriverWait(driver, 15).until(lambda d: path_of(d) != "/auth/confirm")
    except TimeoutException:
        pass  # staying on the route is also safe; the host check below decides
    assert urlparse(driver.current_url).netloc == urlparse(base_url).netloc, driver.current_url


# --------------------------------------------------------------------------
# Signed in
# --------------------------------------------------------------------------

def test_login_reaches_holdings_page(driver, wait, signed_in):
    assert path_of(driver) == "/"
    wait.until(EC.visibility_of_element_located(HOLDINGS_MARKER))
    assert sign_out_visible(driver)


@pytest.mark.parametrize("path", ["/login", "/signup"])
def test_signed_in_visitor_is_sent_away_from_auth_pages(driver, wait, base_url, signed_in, path):
    driver.get(base_url + path)
    wait.until(lambda d: path_of(d) != path)


def test_session_survives_reload(driver, wait, base_url, signed_in):
    driver.refresh()
    wait.until(EC.visibility_of_element_located(HOLDINGS_MARKER))
    assert path_of(driver) == "/"
    assert sign_out_visible(driver)


def test_sign_out_returns_to_login_and_back_asks_for_login(driver, wait, base_url, signed_in):
    wait.until(EC.visibility_of_element_located(HOLDINGS_MARKER))
    # Build app history: / -> /explore -> /
    driver.get(base_url + "/explore")
    wait.until(lambda d: path_of(d) == "/explore")
    driver.get(base_url + "/")
    wait.until(EC.visibility_of_element_located(HOLDINGS_MARKER))
    sign_out(driver, wait)
    wait.until(lambda d: path_of(d) == "/login")

    def assert_nothing_private():
        if not driver.current_url.startswith(base_url):
            return  # left the app: blank start page
        assert path_of(driver) == "/login", driver.current_url
        assert not driver.find_elements(*HOLDINGS_MARKER)
        assert not sign_out_visible(driver)

    assert_nothing_private()
    # Press Back until the browser leaves the app (or stops moving).
    for _ in range(10):
        before = driver.current_url
        driver.back()
        try:
            WebDriverWait(driver, 3).until(lambda d: d.current_url != before)
        except TimeoutException:
            break  # start of history
        time.sleep(0.5)  # let a redirect or restored page settle before checking
        assert_nothing_private()
        if not driver.current_url.startswith(base_url):
            break
    else:
        pytest.fail("Back never left the app after 10 presses")

    driver.get(base_url + "/")
    wait.until(lambda d: path_of(d) == "/login")


# --------------------------------------------------------------------------
# Phone width
# --------------------------------------------------------------------------

def test_login_and_sign_out_at_phone_width(driver, wait, base_url, test_user):
    # CDP emulation: a real window can't be made 390 px wide in headed Chrome.
    driver.execute_cdp_cmd(
        "Emulation.setDeviceMetricsOverride",
        {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True},
    )
    log_in(driver, wait, base_url, test_user["email"], test_user["password"])
    wait.until(lambda d: path_of(d) == "/")
    wait.until(EC.visibility_of_element_located(HOLDINGS_MARKER))
    assert driver.execute_script("return window.innerWidth") <= 400

    sign_out(driver, wait)
    wait.until(lambda d: path_of(d) == "/login")
    assert driver.find_element(*SUBMIT_BUTTON).is_displayed()
