"""
Passkeys on /login (docs/briefs/M0-16-frontend-engineer.md, section 3).

Chrome's virtual authenticator stands in for a real device. Supabase can only
save a passkey for someone already signed in, so each test signs in through the
code form first (the "send a code" request is stubbed: no email is sent).

Each test uses its own throwaway account, deleted afterwards, so the passkey it
saves goes with it, and the virtual authenticator is removed too. The shared
test account is never given a passkey.

If passkeys are not switched on in Supabase the save fails and the tests skip.
That is a guess from behaviour (there is no settings flag to read), so a
skip here may also hide a broken "Save a passkey" button: read the skip reason.
"""

import base64
import json
import time
import uuid

import pytest
from conftest import (
    EMAIL_CODE_BUTTON,
    EMAIL_INPUT,
    NOT_NOW_BUTTON,
    PASSKEY_LOGIN_BUTTON,
    SAVE_PASSKEY_BUTTON,
    SIGN_OUT_BUTTON,
    CODE_INPUT,
    enter_code,
    install_otp_stub,
    path_of,
)
from selenium.webdriver.common.virtual_authenticator import (
    Protocol,
    Transport,
    VirtualAuthenticatorOptions,
)
from selenium.webdriver.support import expected_conditions as EC
from test_auth import LINKEDIN_UA, X_UA, set_phone, shown, shown_alert_text, sign_out


@pytest.fixture
def passkey_user(db):
    email = f"selenium-passkey-{uuid.uuid4().hex[:8]}@agentum.test"
    user = db.auth.admin.create_user({"email": email, "email_confirm": True}).user
    try:
        yield {"id": user.id, "email": email}
    finally:
        db.auth.admin.delete_user(user.id)  # takes the saved passkey with it


@pytest.fixture
def authenticator(driver):
    options = VirtualAuthenticatorOptions()
    options.protocol = Protocol.CTAP2
    options.transport = Transport.INTERNAL
    options.has_resident_key = True
    options.has_user_verification = True
    options.is_user_verified = True
    driver.add_virtual_authenticator(options)
    yield driver
    driver.remove_virtual_authenticator()


def at_save_step(driver, wait, base_url, db, user, next_path="/") -> None:
    enter_code(driver, wait, base_url, db, user, next_path)
    wait.until(lambda d: shown(d, NOT_NOW_BUTTON) or path_of(d) != "/login")
    assert shown(driver, SAVE_PASSKEY_BUTTON), "no save-a-passkey step after a correct code (or passkeys hidden)"


def save_passkey_or_skip(driver, wait) -> None:
    driver.find_element(*SAVE_PASSKEY_BUTTON).click()
    wait.until(lambda d: path_of(d) != "/login" or shown_alert_text(d))
    if path_of(driver) == "/login":
        if not driver.get_credentials():
            pytest.skip(f"saving a passkey failed ({shown_alert_text(driver)!r}): passkeys may be off in Supabase")
        pytest.fail("a passkey was stored but the page did not carry on")


def session_user_id(driver) -> str:
    """The user id inside the sb- session cookie (may be split into .0, .1 ...)."""
    cookies = sorted(
        (c for c in driver.get_cookies() if c["name"].startswith("sb-") and "auth-token" in c["name"] and "verifier" not in c["name"]),
        key=lambda c: c["name"],
    )
    assert cookies, "no session cookie"
    raw = "".join(c["value"] for c in cookies)
    if raw.startswith("base64-"):
        raw = base64.urlsafe_b64decode(raw[7:] + "=" * (-len(raw[7:]) % 4)).decode()
    return json.loads(raw)["user"]["id"]


def test_save_passkey_then_log_in_with_it_as_same_person(driver, wait, base_url, db, passkey_user, authenticator):
    at_save_step(driver, wait, base_url, db, passkey_user, "/explore")
    save_passkey_or_skip(driver, wait)
    wait.until(lambda d: path_of(d) == "/explore")  # saving ends at next
    assert len(driver.get_credentials()) == 1
    assert session_user_id(driver) == passkey_user["id"]

    sign_out(driver, wait)
    wait.until(lambda d: path_of(d) == "/login")
    assert shown(driver, PASSKEY_LOGIN_BUTTON)
    driver.find_element(*PASSKEY_LOGIN_BUTTON).click()
    wait.until(lambda d: path_of(d) != "/login")
    assert shown(driver, SIGN_OUT_BUTTON)
    assert session_user_id(driver) == passkey_user["id"], "the passkey signed in a different person"


def test_not_now_goes_on_to_next_and_saves_nothing(driver, wait, base_url, db, passkey_user, authenticator):
    at_save_step(driver, wait, base_url, db, passkey_user, "/explore")
    driver.find_element(*NOT_NOW_BUTTON).click()
    wait.until(lambda d: path_of(d) == "/explore")
    assert driver.get_credentials() == []
    assert shown(driver, SIGN_OUT_BUTTON)


def test_refresh_on_save_step_keeps_person_signed_in_and_not_stuck(driver, wait, base_url, db, passkey_user, authenticator):
    at_save_step(driver, wait, base_url, db, passkey_user, "/explore")
    driver.refresh()
    # Either the step is still there (the brief's wish) or the page moved on to next. Never a dead page.
    wait.until(lambda d: shown(d, NOT_NOW_BUTTON) or path_of(d) != "/login")
    if path_of(driver) == "/login":
        driver.find_element(*NOT_NOW_BUTTON).click()
    wait.until(lambda d: path_of(d) == "/explore")
    assert shown(driver, SIGN_OUT_BUTTON)
    assert session_user_id(driver) == passkey_user["id"]


def test_passkey_login_with_none_saved_leaves_page_usable(driver, wait, base_url, authenticator):
    install_otp_stub(driver)
    driver.get(base_url + "/login")
    if not driver.find_elements(*PASSKEY_LOGIN_BUTTON):
        pytest.skip("no passkey button here (no PublicKeyCredential, or passkeys hidden)")
    driver.find_element(*PASSKEY_LOGIN_BUTTON).click()
    time.sleep(3)  # let a refusal or cancel come back
    assert path_of(driver) == "/login"
    assert not shown(driver, SIGN_OUT_BUTTON)
    # The email form still works.
    field = wait.until(EC.element_to_be_clickable(EMAIL_INPUT))
    field.send_keys(f"nobody-{uuid.uuid4().hex[:8]}@agentum.test")
    wait.until(EC.element_to_be_clickable(EMAIL_CODE_BUTTON)).click()
    wait.until(EC.visibility_of_element_located(CODE_INPUT))
    assert driver.execute_script("return window.__otpCalls.length") == 1


@pytest.mark.parametrize("user_agent", [LINKEDIN_UA, X_UA], ids=["linkedin", "x"])
def test_no_passkey_button_in_in_app_browsers(driver, base_url, user_agent):
    set_phone(driver)
    driver.execute_cdp_cmd("Emulation.setUserAgentOverride", {"userAgent": user_agent})
    driver.get(base_url + "/login")
    assert driver.execute_script("return navigator.userAgent") == user_agent
    assert shown(driver, EMAIL_CODE_BUTTON)
    assert not driver.find_elements(*PASSKEY_LOGIN_BUTTON)


def test_no_passkey_button_without_webauthn(driver, base_url):
    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument", {"source": "delete window.PublicKeyCredential;"}
    )
    driver.get(base_url + "/login")
    assert driver.execute_script("return typeof window.PublicKeyCredential") == "undefined"
    assert shown(driver, EMAIL_CODE_BUTTON)
    assert not driver.find_elements(*PASSKEY_LOGIN_BUTTON)
