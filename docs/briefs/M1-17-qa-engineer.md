# M1-17: permanent browser test for an idea, from typing to result

The orchestrator ran the script at the end of this file by hand and it passes. Turn it into `testing_scripts/test_idea.py`, using the fixtures in `conftest.py`. You cannot run a browser: check it with `pytest --collect-only`, and the orchestrator will run it.

1. One run covers: type an idea on `/new`, the progress screen, the rules, Run backtest, the result, then the strategy listed on `/strategies` and Home.
2. Check meaning, not exact returns, because prices change every day: the idea text is shown, the rules name the right tickers, both returns and both SPY returns are signed percentages, the return at the top equals the one in the table, the dates run in order, and "Simulated results, not investment advice." is there.
3. A result with a return other than zero never says "The test made no trades".
4. A second test: an empty idea shows an error and sends nothing. A third: a random run id and a random strategy id give not found, not an error page.
5. At 390 px the result page does not scroll sideways.
6. If the page says the AI service is busy or unavailable, skip with that message. Any other failure fails the test.
7. The test account is deleted by its fixture, and its strategies go with it. Do not write to any other table. Each test ends within 60 seconds.

Answer under 80 words.

```python
import base64, time
from selenium.webdriver.common.by import By
OUT = "../.company/screens/e-"
def shot(d, name, w=2540, h=1290):
    d.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", dict(width=w, height=h, deviceScaleFactor=1, mobile=w < 600)); time.sleep(1)
    H = max(h, d.execute_script("return document.documentElement.scrollHeight"))
    print(name, "overflow", d.execute_script("return document.documentElement.scrollWidth-innerWidth"))
    open(OUT + name + ".png", "wb").write(base64.b64decode(d.execute_cdp_cmd("Page.captureScreenshot", dict(clip=dict(x=0, y=0, width=w, height=min(H, 2600), scale=1), captureBeyondViewport=True))["data"]))
def btn(d, t): return d.find_elements(By.XPATH, f"//button[contains(normalize-space(.), '{t}')]")
def until(d, f, s, what):
    t = time.time()
    while time.time() - t < s:
        try:
            r = f(d)
            if r: print(what, f"{time.time()-t:.1f}s"); return r
        except Exception: pass
        time.sleep(.5)
    print("TIMED OUT", what, d.current_url, d.find_element(By.ID, "content").text[:600]); shot(d, "fail"); raise AssertionError(what)
def test_e2e(driver, signed_in, base_url):
    d = driver
    d.get(base_url + "/new")
    d.find_element(By.ID, "idea").send_keys("Buy SPY when RSI drops below 30, sell when it rises above 55")
    btn(d, "Test this idea")[0].click()
    until(d, lambda d: "run=" in d.current_url, 20, "sent")
    time.sleep(1); shot(d, "building")
    until(d, lambda d: btn(d, "Run backtest"), 75, "rules ready")
    print("RULES:", d.find_element(By.ID, "content").text[:900]); shot(d, "rules")
    btn(d, "Run backtest")[0].click()
    until(d, lambda d: "/v/1" in d.current_url, 20, "test started")
    until(d, lambda d: "The numbers" in d.page_source, 75, "result")
    print("RESULT:", d.find_element(By.ID, "content").text[:1500]); shot(d, "result"); shot(d, "result-p", 390, 844)
    url = d.current_url.split("/v/")[0]
    d.get(url); shot(d, "strategy"); d.get(base_url); shot(d, "home"); d.get(base_url + "/strategies"); shot(d, "list")
```
