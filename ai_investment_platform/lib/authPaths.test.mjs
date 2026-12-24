// Run with: node --test lib/   (Node 24 reads the .ts files directly)
import assert from "node:assert/strict";
import test from "node:test";

import { safeNext } from "./authPaths.ts";
import { isInAppBrowser } from "./inAppBrowser.ts";

test("safeNext sends anything off-site or on a sign-in page to /", () => {
  for (const next of [
    null, "", "//evil.com", "/\\evil.com", "/%2Fevil.com", "/%5Cevil.com", "/\t/evil.com",
    "https://evil.com", "javascript:alert(1)", "/a%",
    "/a/..//evil.com", "/.//evil.com", "/a/%2e%2e//evil.com",
    "/login", "/login/", "/login#x", "/login?next=%2Flogin", "/%6cogin", "/%256cogin",
    "/a/../login", "/%2e%2e/login", "/auth", "/auth/confirm?code=x",
    "/x%3F/..//evil.com", "/x%23/..//evil.com", "/x%3F/../login", "/a//evil.com", "/login//",
    "/signup?x=1", "/reset-password", "/update-password/",
  ]) assert.equal(safeNext(next), "/", String(next));
});

test("safeNext keeps ordinary paths unchanged", () => {
  for (const next of ["/", "/explore", "/ticker/ABC?tab=1&x=a%20b", "/loginhelp", "/a?u=/login", "/ticker/BRK.B", "/strategies/1f0c-22/v/3"])
    assert.equal(safeNext(next), next);
});

test("only browsers inside other apps count as in-app", () => {
  const ios = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) ";
  assert.equal(isInAppBrowser(ios + "Version/18.0 Mobile/15E148 Safari/604.1"), false);
  assert.equal(isInAppBrowser(ios + "CriOS/130.0 Mobile/15E148 Safari/604.1"), false);
  assert.equal(isInAppBrowser(ios + "Mobile/15E148 [LinkedInApp]/9.30"), true);
  assert.equal(isInAppBrowser(ios + "Mobile/15E148 Twitter for iPhone/10.0"), true);
});
