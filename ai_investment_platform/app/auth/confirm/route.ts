import { NextResponse, type NextRequest } from "next/server";

import { safeNext } from "@/lib/authPaths";
import { createClient } from "@/lib/supabase/server";

// Where Google and Apple send people back to. The email holds only a 6-digit code,
// never a link: a link signs in whoever opens it, and mail scanners open links first.
// Text from the URL (error_description) is never shown: only fixed codes go to /login.
export async function GET(request: NextRequest) {
  const params = request.nextUrl.searchParams;
  const next = safeNext(params.get("next"));
  const to = (path: string) => NextResponse.redirect(new URL(path, request.url));
  const supabase = await createClient();

  const code = params.get("code");

  if (code) {
    const { error } = await supabase.auth.exchangeCodeForSession(code);
    if (!error) return to(next);
    // A reload sends the used code again: if the session exists, carry on.
    const { data } = await supabase.auth.getUser();
    if (data.user) return to(next);
    return to("/login?error=signin");
  }

  if (params.get("error")) {
    return to(
      params.get("error") === "access_denied" ? "/login?error=cancelled" : "/login?error=signin",
    );
  }
  return to("/login?error=link");
}
