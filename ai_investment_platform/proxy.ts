import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";

import { isPublicPath, LEGACY_AUTH_PAGES, safeNext } from "@/lib/authPaths";

export async function proxy(request: NextRequest) {
  let response = NextResponse.next({ request });

  const supabase = createServerClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY!,
    {
      cookies: {
        getAll: () => request.cookies.getAll(),
        setAll(cookiesToSet, headers) {
          cookiesToSet.forEach(({ name, value }) => request.cookies.set(name, value));
          response = NextResponse.next({ request });
          cookiesToSet.forEach(({ name, value, options }) =>
            response.cookies.set(name, value, options),
          );
          Object.entries(headers ?? {}).forEach(([k, v]) => response.headers.set(k, v));
        },
      },
    },
  );

  // getUser() checks the token with Supabase and refreshes it when needed.
  const {
    data: { user },
  } = await supabase.auth.getUser();
  const { pathname } = request.nextUrl;

  const redirectTo = (path: string) => {
    const redirect = NextResponse.redirect(new URL(path, request.url));
    // Keep any refreshed session cookies on the redirect.
    response.cookies.getAll().forEach((c) => redirect.cookies.set(c));
    return redirect;
  };

  if (LEGACY_AUTH_PAGES.includes(pathname)) return redirectTo("/login");
  if (!user && !isPublicPath(pathname)) {
    // Sign-in codes and errors never travel inside next.
    const kept = new URLSearchParams(request.nextUrl.searchParams);
    ["code", "token_hash", "error", "error_code", "error_description"].forEach((k) => kept.delete(k));
    const qs = kept.size ? `?${kept}` : "";
    const next = safeNext(pathname + qs);
    return redirectTo(next === "/" && !qs ? "/login" : `/login?next=${encodeURIComponent(next)}`);
  }
  if (user && pathname === "/login") return redirectTo(safeNext(request.nextUrl.searchParams.get("next")));
  return response;
}

export const config = {
  // Skip only Next's assets and the exact files in public/ (a path like /ticker/AAPL.png still needs login).
  matcher: [
    "/((?!_next/static/|_next/image|favicon\\.ico$|(?:file|globe|next|vercel|window)\\.svg$|assay-(?:tall|wide)(?:-night)?\\.webp$).*)",
  ],
};
