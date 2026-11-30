"""
Shared pytest fixtures for the Selenium test scripts.

Both the backend (http://localhost:8000) and the frontend
(http://localhost:3000) must already be running before the tests start.
Set BASE_URL to point at a different frontend, and HEADLESS=1 to run
Chrome without opening a window.
"""

import os

import pytest
from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait

BASE_URL = os.environ.get("BASE_URL", "http://localhost:3000").rstrip("/")


@pytest.fixture
def base_url() -> str:
    return BASE_URL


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


@pytest.fixture
def wait(driver) -> WebDriverWait:

    # Default 15s wait for normal page interactions.
    return WebDriverWait(driver, 15)
