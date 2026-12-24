import { createClient } from "@/lib/supabase/client";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

// Message to show for a failed call: the server's own text for ApiError
// (403), otherwise the caller's fallback.
export function errorMessage(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback;
}

// Every call to the FastAPI backend goes through here so it carries the login token.
export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const supabase = createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();

  const headers = new Headers(init.headers);
  if (session) headers.set("Authorization", `Bearer ${session.access_token}`);

  const res = await fetch(`${process.env.NEXT_PUBLIC_TRIGGER_API_URL}${path}`, {
    ...init,
    headers,
  });

  if (res.status === 401) {
    // Sign out first, or /login would bounce a still-"signed in" user straight back.
    await supabase.auth.signOut({ scope: "local" });
    // Full reload, so no signed-in state lingers. apiFetch has no router to use.
    window.location.replace(`${window.location.origin}/login`);
    throw new ApiError(401, "Your session has ended. Please sign in again.");
  }
  if (res.status === 403) {
    const body = await res.json().catch(() => null);
    throw new ApiError(403, typeof body?.detail === "string" ? body.detail : "Not allowed.");
  }
  return res;
}
