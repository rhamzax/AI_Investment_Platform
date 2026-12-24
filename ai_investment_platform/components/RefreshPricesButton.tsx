"use client";

import { RefreshCw } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { apiFetch, errorMessage } from "@/lib/api";

export function RefreshPricesButton({ lastSynced }: { lastSynced: string | null }) {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleClick() {
    setLoading(true);
    setError("");
    try {
      const res = await apiFetch("/prices/sync", { method: "POST" });
      if (!res.ok) throw new Error(`Request failed (${res.status})`);
      router.refresh();
    } catch (err) {
      setError(errorMessage(err, "Couldn't reach the trigger endpoint."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col items-end gap-1">
      <button
        onClick={handleClick}
        disabled={loading}
        className="inline-flex min-h-11 items-center gap-1.5 rounded-full border border-line px-3.5 text-xs font-medium transition-colors hover:bg-card-hover disabled:cursor-not-allowed disabled:opacity-50"
      >
        <RefreshCw size={14} strokeWidth={2} aria-hidden="true" className={loading ? "animate-spin motion-reduce:animate-none" : ""} />
        {loading ? "Syncing…" : "Refresh Prices"}
      </button>
      {error ? (
        <p role="alert" className="text-xs text-critical">
          {error}
        </p>
      ) : lastSynced ? (
        <p className="text-xs text-ink-muted">
          {/* lastSynced is a bare YYYY-MM-DD; parse it as local midnight, not
              UTC, or it renders as the previous day west of Greenwich. */}
          Prices as of {new Date(`${lastSynced}T00:00:00`).toLocaleDateString("en-US")}
        </p>
      ) : null}
    </div>
  );
}
