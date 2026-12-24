const AUTH_PAGES = ["/login"];

// Removed pages. Old links and bookmarks go to /login.
export const LEGACY_AUTH_PAGES = ["/signup", "/reset-password", "/update-password"];

// Pages a signed-out visitor may open. Also where the Sidebar is hidden.
export function isAuthPath(pathname: string): boolean {
  return (
    AUTH_PAGES.includes(pathname) ||
    pathname === "/auth" ||
    pathname.startsWith("/auth/")
  );
}

// Only a path on this site. Rejects "//host", backslashes, control characters
// (browsers strip tabs and newlines, so "/\t/host" would become "//host") and
// full URLs.
// Also "/" for auth pages and removed pages, however written: query strings,
// "/login/", "/%6cogin", "/a/../login".
const SAFE = /^\/(?![/\\])[^\\\u0000-\u001f\u007f]*$/;
export function safeNext(next: string | null, fallback = "/"): string {
  if (!next || !SAFE.test(next)) return fallback;
  let p = next;
  try {
    for (let i = 0; i < 4; i++) {
      const d = decodeURIComponent(p);
      if (d === p) break;
      p = d;
    }
  } catch {
    return fallback;
  }
  if (!SAFE.test(p)) return fallback;
  const path = new URL(p, "http://x").pathname.replace(/\/+$/, "") || "/";
  // "/a/..//host" resolves to "//host", which leaves the site as a relative redirect.
  if (!SAFE.test(path)) return fallback;
  return isAuthPath(path) || LEGACY_AUTH_PAGES.includes(path) ? fallback : next;
}
