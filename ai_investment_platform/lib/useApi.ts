"use client";

import { useEffect, useState } from "react";

import { apiFetch, errorMessage } from "@/lib/api";
import { detailText, NETWORK_ERROR } from "@/lib/m1Api";

type State<T> = { path: string | null; data?: T; error?: string };

// Reads one FastAPI route. `path` null waits. A new path shows as loading, never as the old path's data.
export function useApi<T>(path: string | null) {
  const [state, setState] = useState<State<T>>({ path: null });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (!path) return;
    let live = true;
    apiFetch(path)
      .then(async (res) => {
        const body: unknown = await res.json().catch(() => null);
        if (!live) return;
        if (res.ok && body != null) setState({ path, data: body as T });
        else setState({ path, error: detailText((body ?? {}) as Record<string, unknown>, "We couldn't load this. Try again.") });
      })
      .catch((err) => live && setState({ path, error: errorMessage(err, NETWORK_ERROR) }));
    return () => {
      live = false;
    };
  }, [path, attempt]);

  const current = !!path && state.path === path;
  return {
    data: current ? state.data : undefined,
    error: current ? state.error : undefined,
    loading: !!path && !(current && (state.data !== undefined || state.error !== undefined)),
    // Fetches again and keeps showing the old data until the new arrives.
    refresh: () => setAttempt((n) => n + 1),
    reload: () => {
      setState({ path: null });
      setAttempt((n) => n + 1);
    },
  };
}
