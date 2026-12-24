// Browsers inside other apps. Google refuses sign-in there (disallowed_useragent).
// A false negative is harmless: the email code still works.
export function isInAppBrowser(ua: string): boolean {
  if (/LinkedInApp|Twitter|FBAN|FBAV|Instagram/i.test(ua)) return true;
  if (/; wv\)/.test(ua)) return true;
  return /AppleWebKit/.test(ua) && /Mobile\//.test(ua) && !/Safari\//.test(ua);
}
