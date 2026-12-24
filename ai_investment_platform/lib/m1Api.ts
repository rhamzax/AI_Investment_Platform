import { apiFetch } from "@/lib/api";

// Every change goes through FastAPI. Returns the status and the JSON body ({} when there is none).
export async function postJson(path: string, body: unknown) {
  const res = await apiFetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data: Record<string, unknown> = await res.json().catch(() => ({}));
  return { status: res.status, data };
}

// FastAPI errors are {"detail": "..."} for our own messages. Anything else gets the fallback.
export const detailText = (data: Record<string, unknown>, fallback: string) =>
  typeof data.detail === "string" ? data.detail : fallback;

export const NETWORK_ERROR = "Couldn't reach Agentum. Check your connection and try again.";
