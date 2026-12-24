// Browsers inside other apps. Google refuses sign-in there (disallowed_useragent).
// A wrong match is not harmless: a false positive hides Google and Apple sign-in from
// someone in a real browser, and a false negative shows a button Google then refuses.
// The email code works either way. Recheck when we send our own email.
// Home-screen apps are not in-app browsers: the page checks for that, not this function.
export function isInAppBrowser(ua: string): boolean {
  if (/LinkedInApp|Twitter|FBAN|FBAV|Instagram/i.test(ua)) return true;
  if (/; wv\)/.test(ua)) return true;
  return /AppleWebKit/.test(ua) && /Mobile\//.test(ua) && !/Safari\//.test(ua);
}
