"""
The new look (docs/briefs/M0-16-frontend-engineer.md, sections 1 to 3):
dark by default, a light switch that survives a reload, the sign-in artwork,
and the phone layout with bottom tabs. Console errors (including hydration
warnings) fail every test through the autouse check in conftest.py.
"""

import time
import urllib.error
import urllib.request
from urllib.parse import unquote, urljoin

import pytest
from conftest import button_with_text, path_of
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
from test_auth import set_phone, shown

THEME_BUTTON = button_with_text("Light mode")
DARK_BUTTON = button_with_text("Dark mode")
COLOR_SCHEME = "return getComputedStyle(document.documentElement).colorScheme"
BACKGROUND = "return getComputedStyle(document.body).backgroundColor"


def prefer_light_system(driver) -> None:
    driver.execute_cdp_cmd(
        "Emulation.setEmulatedMedia", {"features": [{"name": "prefers-color-scheme", "value": "light"}]}
    )


def luminance(rgb: str) -> float:
    r, g, b = (float(x) for x in rgb[rgb.index("(") + 1 : rgb.index(")")].replace("/", ",").split(",")[:3])
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255


def click_theme_button(driver, wait, locator) -> None:
    wait.until(lambda d: shown(d, locator) or _open_menu(d))
    next(e for e in driver.find_elements(*locator) if e.is_displayed()).click()


def _open_menu(d) -> bool:
    for b in d.find_elements("css selector", "button[aria-label*='enu' i]"):
        if b.is_displayed():
            b.click()
            break
    return False


# --- theme ------------------------------------------------------------------

def test_dark_on_first_visit_even_when_system_prefers_light(driver, base_url):
    prefer_light_system(driver)
    driver.get(base_url + "/login")
    assert driver.execute_script("return document.documentElement.getAttribute('data-theme')") != "light"
    assert driver.execute_script(COLOR_SCHEME).split()[0] == "dark"
    assert luminance(driver.execute_script(BACKGROUND)) < 0.35, "page is not dark"


@pytest.mark.parametrize("phone", [True, False], ids=["phone-390", "desktop"])
def test_light_switch_works_and_survives_reload(driver, wait, base_url, signed_in, phone):
    if phone:
        set_phone(driver)
    prefer_light_system(driver)
    driver.get(base_url + "/explore")
    assert driver.execute_script(COLOR_SCHEME).split()[0] == "dark"
    click_theme_button(driver, wait, THEME_BUTTON)
    wait.until(lambda d: d.execute_script("return document.documentElement.getAttribute('data-theme')") == "light")
    assert driver.execute_script(COLOR_SCHEME).split()[0] == "light"
    assert luminance(driver.execute_script(BACKGROUND)) > 0.6

    driver.refresh()
    wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
    assert driver.execute_script("return document.documentElement.getAttribute('data-theme')") == "light"
    assert luminance(driver.execute_script(BACKGROUND)) > 0.6
    # The button now offers the way back.
    assert driver.find_elements(*DARK_BUTTON)


# --- artwork ----------------------------------------------------------------

def test_signed_out_visitor_can_load_the_sign_in_artwork(driver, wait, base_url):
    driver.get(base_url + "/login")
    # The artwork is a CSS background, so look at what the browser downloaded.
    loaded = "return performance.getEntriesByType('resource').map(e => e.name).filter(n => n.includes('assay-'))"
    wait.until(lambda d: d.execute_script(loaded))
    sources = driver.execute_script(loaded)
    art = [s for s in sources if "assay" in unquote(s)]
    assert art, f"no assay-* artwork on /login: {sources}"
    assert len({unquote(s).split("assay-")[1].split(".")[0].split("&")[0] for s in art}) == 1, "more than one artwork served"
    # And a plain request with no cookies gets the image, not a redirect to /login.
    for src in art:
        request = urllib.request.Request(urljoin(base_url + "/", src))
        with urllib.request.urlopen(request, timeout=20) as response:
            assert response.status == 200
            assert response.headers.get_content_type().startswith("image/"), response.headers.get_content_type()
            assert "/login" not in response.geturl()


# --- phone layout -----------------------------------------------------------

BOTTOM_BAR_JS = """
const bars = [...document.querySelectorAll('*')].filter(e => {
  const s = getComputedStyle(e), r = e.getBoundingClientRect();
  return (s.position === 'fixed' || s.position === 'sticky') && r.width >= innerWidth * 0.8
    && r.height > 20 && r.top > innerHeight / 2 && r.bottom >= innerHeight - 2;
});
return bars.length ? bars[0] : null;
"""


def bottom_bar(driver):
    return driver.execute_script(BOTTOM_BAR_JS)


@pytest.mark.parametrize("path", ["/login", "/", "/explore"])
def test_phone_nothing_wider_than_screen(driver, wait, base_url, db, test_user, path):
    set_phone(driver)
    if path != "/login":
        from conftest import sign_in
        sign_in(driver, wait, base_url, db, test_user)
    driver.get(base_url + path)
    time.sleep(1)
    wide = driver.execute_script(
        "return [document.documentElement.scrollWidth, innerWidth,"
        " [...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > innerWidth + 1"
        " && !e.closest('table, [style*=\"overflow\"], .overflow-x-auto, .overflow-auto')).slice(0, 5).map(e => e.tagName + '.' + e.className)]"
    )
    assert wide[0] <= wide[1], f"page scrolls sideways: {wide[0]} px in {wide[1]} px; offenders: {wide[2]}"


@pytest.mark.parametrize("path", ["/", "/explore"])
def test_phone_content_and_focus_never_hide_under_bottom_tabs(driver, wait, base_url, db, test_user, path):
    from conftest import sign_in

    set_phone(driver)
    sign_in(driver, wait, base_url, db, test_user)
    driver.get(base_url + path)
    wait.until(lambda d: bottom_bar(d) is not None)
    bar = bottom_bar(driver)

    # 1. Scrolled to the end, the last piece of content sits above the bar.
    driver.execute_script("window.scrollTo(0, document.documentElement.scrollHeight)")
    time.sleep(0.5)
    gap = driver.execute_script(
        "const bar = arguments[0].getBoundingClientRect().top;"
        "const main = document.querySelector('main') || document.body;"
        "let low = 0;"
        "for (const e of main.querySelectorAll('*')) {"
        "  if (arguments[0].contains(e) || e.children.length) continue;"
        "  const r = e.getBoundingClientRect();"
        "  if (r.width && r.height && getComputedStyle(e).position !== 'fixed') low = Math.max(low, r.bottom);"
        "}"
        "return bar - low;",
        bar,
    )
    assert gap >= -1, f"content runs {-gap:.0f} px under the bottom tabs"

    # 2. Tab through the page: the focused element is never behind the bar.
    hidden = []
    for step in range(60):
        ActionChains(driver).send_keys(Keys.TAB).perform()
        info = driver.execute_script(
            "const a = document.activeElement, b = arguments[0];"
            "if (!a || a === document.body || b.contains(a)) return null;"
            "const r = a.getBoundingClientRect(), t = b.getBoundingClientRect();"
            "return r.bottom > t.top + 1 && r.top < t.bottom ? a.outerHTML.slice(0, 80) : null;",
            bar,
        )
        if info:
            hidden.append(info)
    assert not hidden, f"keyboard focus landed behind the bottom tabs: {hidden[:3]}"
