const AUTH_PAGES = ["/login"];

// Removed pages. Old links and bookmarks go to /login.
export const LEGACY_AUTH_PAGES = ["/signup", "/reset-password", "/update-password"];

// Pages a signed-out visitor may open. Also where the navigation is hidden.
export function isAuthPath(pathname: string): boolean {
  return (
    AUTH_PAGES.includes(pathname) ||
    pathname === "/auth" ||
    pathname.startsWith("/auth/")
  );
}

// The only two pages, besides sign-in, that a signed-out visitor may read. Exact matches: /terms/x is not public.
export const LEGAL_PAGES = ["/terms", "/privacy"];

export const isPublicPath = (pathname: string): boolean => isAuthPath(pathname) || LEGAL_PAGES.includes(pathname);

// Where to go after sign-in: a path on this site that is not a sign-in page.
// The path is resolved first, then checked, and the checked value is what is
// returned, so the browser can never read it differently. Plain characters only:
// any % in the path is refused, which rules out every encoded trick.
export function safeNext(next: string | null, fallback = "/"): string {
  const base = "http://site.invalid";
  if (!next?.startsWith("/") || !URL.canParse(next, base)) return fallback;
  const url = new URL(next, base);
  const path = url.pathname.replace(/\/$/, "");
  if (url.origin !== base || !/^(\/[\w.~-]+)*$/.test(path)) return fallback;
  if (isAuthPath(path) || LEGACY_AUTH_PAGES.includes(path)) return fallback;
  return url.pathname + url.search + url.hash;
}
