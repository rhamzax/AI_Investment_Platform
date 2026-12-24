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
export function safeNext(next: string | null, fallback = "/"): string {
  return next && /^\/(?![/\\])[^\\\u0000-\u001f\u007f]*$/.test(next) ? next : fallback;
}
