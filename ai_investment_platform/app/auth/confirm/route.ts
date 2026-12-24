import type { EmailOtpType } from "@supabase/supabase-js";
import { NextResponse, type NextRequest } from "next/server";

import { safeNext } from "@/lib/authPaths";
import { createClient } from "@/lib/supabase/server";

// Where Google, Apple and the emailed link send people back to.
// Text from the URL (error_description) is never shown: only fixed codes go to /login.
export async function GET(request: NextRequest) {
  const params = request.nextUrl.searchParams;
  const next = safeNext(params.get("next"));
  const to = (path: string) => NextResponse.redirect(new URL(path, request.url));
  const supabase = await createClient();

  const code = params.get("code");
  const tokenHash = params.get("token_hash");
  const type = params.get("type") as EmailOtpType | null;

  if (code) {
    const { error } = await supabase.auth.exchangeCodeForSession(code);
    if (!error) return to(next);
    // A reload sends the used code again: if the session exists, carry on.
    const { data } = await supabase.auth.getUser();
    if (data.user) return to(next);
    return to("/login?error=signin");
  }

  if (tokenHash && type) {
    const { error } = await supabase.auth.verifyOtp({ type, token_hash: tokenHash });
    if (!error) return to(next);
    return to("/login?error=link");
  }

  if (params.get("error")) {
    return to(
      params.get("error") === "access_denied" ? "/login?error=cancelled" : "/login?error=signin",
    );
  }
  return to("/login?error=link");
}
