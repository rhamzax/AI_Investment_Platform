# M0-24 Fail the tests on any browser error

Hamza saw a hydration error in his browser that no test caught. The cause was his Katalon extension, which adds an attribute to <html> before React loads. It is fixed with suppressHydrationWarning in app/layout.tsx. Change only testing_scripts/.

1. In conftest.py, turn on Chrome's browser log and add a check that runs after every Selenium test: any SEVERE console entry or uncaught exception fails the test and prints it. Allow only named, explained exceptions, such as the 400 Supabase returns for a wrong password in the tests that cause it on purpose. Never allow a whole category.
2. Add test_pages.py: open every page signed out and signed in, at 390 px first and then desktop. For each: no console errors, no Next.js error overlay, no sideways scrolling, a page title and one h1. Pages: /, /explore, /ticker/<one that exists>, /login, /signup, /reset-password, /update-password, and an address that does not exist.
3. Add a regression test for the extension: before the page loads, use Chrome's Page.addScriptToEvaluateOnNewDocument to set an attribute on <html>, then check that no hydration error is logged. Say in the test how you know it would fail without the fix.
4. If a page breaks a check, leave the test failing and report the bug. Do not loosen the check.

Read the current testing_scripts/ first: your login tests are merged. Never write a real ticker, holding or amount from the database into a file. You cannot run Selenium here. Run `python -m pytest testing_scripts --collect-only -q`.

Reply with the tests added, real output and what you expect to fail.
