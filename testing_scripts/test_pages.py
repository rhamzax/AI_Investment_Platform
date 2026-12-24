"""
Every page, signed out and signed in, at 390 px first and then desktop.

Each page must have: no console errors (checked after every test by the
browser_errors_check fixture in conftest.py), no Next.js error overlay, no
sideways scrolling, a page title and exactly one h1.

Signed out, the pages behind login send the visitor to /login, so those rows
check the page the visitor really lands on.
"""

import re
import time
import uuid

import pytest
from conftest import collect_severe, held_tickers, log_in, path_of
from selenium.webdriver.support.ui import WebDriverWait

VIEWPORTS = {  # phone first
    "phone-390": {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True},
    "desktop": {"width": 1400, "height": 1000, "deviceScaleFactor": 1, "mobile": False},
}
PAGES = ["/", "/explore", "/ticker/<ticker>", "/login", "/signup", "/reset-password", "/update-password"]
MISSING = f"/no-such-page-{uuid.uuid4().hex[:8]}"

# The dev overlay lives in a shadow root, and its corner badge is there even
# without an error, so look for the dialog itself.
OVERLAY_JS = """
for (const portal of document.querySelectorAll('nextjs-portal')) {
  const root = portal.shadowRoot;
  if (root && root.querySelector('[data-nextjs-dialog], [data-nextjs-dialog-overlay], [data-nextjs-error-overlay]')) return true;
}
return /Application error: a client-side exception/i.test(document.body.innerText);
"""
OVERFLOW_JS = """
const d = document.documentElement;
return [d.scrollWidth, d.clientWidth, document.body.scrollWidth];
"""


@pytest.fixture
def ticker(db) -> str:
    # Read at run time from the database, never written into a file.
    held = sorted(held_tickers(db))
    if not held:
        pytest.skip("no holding in the database, so no ticker page that exists")
    return held[0]


def set_viewport(driver, name: str) -> None:
    driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", VIEWPORTS[name])


def open_page(driver, url: str) -> None:
    """driver.get waits for React, which a 404 page (no buttons or links) never shows."""
    driver.execute_script("window.location.assign(arguments[0])", url)
    WebDriverWait(driver, 15).until(lambda d: d.execute_script("return document.readyState") == "complete")
    WebDriverWait(driver, 15).until(lambda d: d.find_elements("css selector", "h1"))
    time.sleep(1.5)  # late errors: hydration, effects, data fetches


def check_page(driver, where: str) -> None:
    assert not driver.execute_script(OVERLAY_JS), f"{where}: Next.js error overlay is showing"
    scroll, client, body = driver.execute_script(OVERFLOW_JS)
    assert max(scroll, body) <= client, f"{where}: scrolls sideways ({max(scroll, body)} px wide in {client} px)"
    assert driver.title.strip(), f"{where}: no page title"
    h1s = driver.find_elements("css selector", "h1")
    assert len(h1s) == 1, f"{where}: {len(h1s)} h1 elements, expected 1"


@pytest.mark.parametrize("path", PAGES)
@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_page_signed_out(driver, base_url, viewport, path, ticker):
    set_viewport(driver, viewport)
    open_page(driver, base_url + path.replace("<ticker>", ticker))
    check_page(driver, f"signed out {viewport} {path} (at {path_of(driver)})")


@pytest.mark.parametrize("path", PAGES)
@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_page_signed_in(driver, wait, base_url, test_user, viewport, path, ticker):
    set_viewport(driver, viewport)
    log_in(driver, wait, base_url, test_user["email"], test_user["password"])
    wait.until(lambda d: path_of(d) != "/login")
    open_page(driver, base_url + path.replace("<ticker>", ticker))
    check_page(driver, f"signed in {viewport} {path} (at {path_of(driver)})")


@pytest.mark.parametrize("signed_in_user", [False, True], ids=["signed-out", "signed-in"])
@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_missing_page(driver, wait, base_url, test_user, allow_browser_error, viewport, signed_in_user):
    # Chrome logs the 404 of the page itself as a console error. Allowed for
    # this one address only.
    allow_browser_error(
        re.escape(base_url + MISSING) + r" - Failed to load resource.*status of 404",
        "the address does not exist on purpose, so the server answers 404",
    )
    set_viewport(driver, viewport)
    if signed_in_user:
        log_in(driver, wait, base_url, test_user["email"], test_user["password"])
        wait.until(lambda d: path_of(d) != "/login")
    open_page(driver, base_url + MISSING)
    assert path_of(driver) == MISSING, "a missing page must not redirect"
    check_page(driver, f"{'signed in' if signed_in_user else 'signed out'} {viewport} {MISSING}")


# --------------------------------------------------------------------------
# Browser extensions that edit <html> before React loads (Hamza's Katalon bug)
# --------------------------------------------------------------------------

# Runs before any page script, when <html> may not exist yet.
EXTENSION_JS = """
const mark = () => {
  const html = document.documentElement;
  if (html) html.setAttribute('data-test-extension', 'injected');
  return !!html;
};
if (!mark()) {
  new MutationObserver((_, observer) => { if (mark()) observer.disconnect(); })
    .observe(document, { childList: true });
}
"""
HYDRATION_MESSAGE = re.compile(r"hydrat|server rendered HTML|didn't match|did not match", re.I)


@pytest.mark.parametrize("path", ["/login", "/signup"])
def test_extension_attribute_on_html_causes_no_hydration_error(driver, base_url, path):
    """
    How we know this fails without the fix: React in dev mode compares the
    server's <html> attributes with its own and logs a console.error ("A tree
    hydrated but some attributes of the server rendered HTML didn't match...")
    for any extra one. suppressHydrationWarning on <html> in app/layout.tsx is
    the only thing that silences that, which is exactly Hamza's report. This
    test adds such an attribute the way the extension does, before the page
    loads. It has NOT been run against a build without the fix: remove the
    prop locally to confirm it goes red. Needs `next dev`: a production build
    never logs this warning, so the test cannot fail there.
    """
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": EXTENSION_JS})
    driver.get(base_url + path)  # waits until React has hydrated
    time.sleep(1.5)
    attribute = driver.execute_script("return document.documentElement.getAttribute('data-test-extension')")
    assert attribute == "injected", "the test did not manage to change <html> before the page loaded"
    hydration = [m for m in collect_severe(driver) if HYDRATION_MESSAGE.search(m)]
    assert not hydration, "hydration error with an extra attribute on <html>:\n" + "\n".join(hydration)
