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
from conftest import collect_severe, held_tickers, path_of, sign_in
from selenium.webdriver.support.ui import WebDriverWait

VIEWPORTS = {  # phone first
    "phone-390": {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": True},
    "desktop": {"width": 1400, "height": 1000, "deviceScaleFactor": 1, "mobile": False},
}
# /signup, /reset-password and /update-password are gone: they send visitors to /login (test_auth.py).
PAGES = ["/", "/explore", "/ticker/<ticker>", "/login"]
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


def resolve(request, path: str) -> tuple[str, str]:
    """(real path, path to show in messages). The ticker fixture is only asked for by the ticker case."""
    if "<ticker>" not in path:
        return path, path
    return path.replace("<ticker>", request.getfixturevalue("ticker")), path


def masked(text: str, real: str, template: str) -> str:
    """Keeps a real ticker out of failure messages: the real path becomes its template."""
    return text.replace(real, template)


@pytest.mark.parametrize("path", PAGES)
@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_page_signed_out(request, driver, base_url, viewport, path):
    real, shown_path = resolve(request, path)
    set_viewport(driver, viewport)
    open_page(driver, base_url + real)
    check_page(driver, masked(f"signed out {viewport} {shown_path} (at {path_of(driver)})", real, shown_path))


@pytest.mark.parametrize("path", PAGES)
@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_page_signed_in(request, driver, wait, base_url, db, test_user, viewport, path):
    real, shown_path = resolve(request, path)
    set_viewport(driver, viewport)
    sign_in(driver, wait, base_url, db, test_user)
    open_page(driver, base_url + real)
    check_page(driver, masked(f"signed in {viewport} {shown_path} (at {path_of(driver)})", real, shown_path))


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_missing_page_signed_out_goes_to_login(driver, base_url, viewport):
    # By design the app sends every signed-out visitor to /login, whatever the address.
    set_viewport(driver, viewport)
    open_page(driver, base_url + MISSING)
    assert path_of(driver) == "/login", f"signed out {viewport}: a missing page ended at {path_of(driver)}"
    check_page(driver, f"signed out {viewport} missing page (at /login)")


@pytest.mark.parametrize("viewport", VIEWPORTS)
def test_missing_page_signed_in_shows_not_found(driver, wait, base_url, db, test_user, allow_browser_error, viewport):
    # Chrome logs the 404 of the page itself as a console error. Allowed for
    # this one address only.
    allow_browser_error(
        re.escape(base_url + MISSING) + r" - Failed to load resource.*status of 404",
        "the address does not exist on purpose, so the server answers 404",
    )
    set_viewport(driver, viewport)
    sign_in(driver, wait, base_url, db, test_user)
    open_page(driver, base_url + MISSING)
    assert path_of(driver) == MISSING, "a missing page must not redirect when signed in"
    check_page(driver, f"signed in {viewport} missing page")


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


@pytest.mark.parametrize("path", ["/login"])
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
    driver.get(base_url + path)
    if not driver.find_elements("css selector", "nextjs-portal"):
        pytest.skip("production build (no Next.js dev overlay): React only logs this hydration warning in `next dev`, so this test cannot fail here")
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": EXTENSION_JS})
    driver.get(base_url + path)  # waits until React has hydrated
    time.sleep(1.5)
    attribute = driver.execute_script("return document.documentElement.getAttribute('data-test-extension')")
    assert attribute == "injected", "the test did not manage to change <html> before the page loaded"
    hydration = [m for m in collect_severe(driver) if HYDRATION_MESSAGE.search(m)]
    assert not hydration, "hydration error with an extra attribute on <html>:\n" + "\n".join(hydration)
