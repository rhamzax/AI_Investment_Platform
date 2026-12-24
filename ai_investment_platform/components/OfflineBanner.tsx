"use client";

import { useSyncExternalStore } from "react";

function subscribe(cb: () => void) {
  window.addEventListener("online", cb);
  window.addEventListener("offline", cb);
  return () => {
    window.removeEventListener("online", cb);
    window.removeEventListener("offline", cb);
  };
}

// The status region is always mounted and only its text changes, so screen readers announce it.
export function OfflineBanner() {
  const online = useSyncExternalStore(subscribe, () => navigator.onLine, () => true);
  return (
    <div role="status">
      {online ? null : (
        <p className="mx-5 mt-4 grid gap-1 rounded-2xl bg-neutral-surface px-4 py-3 min-[900px]:mx-10">
          <strong className="font-semibold">You&rsquo;re offline</strong>
          <span className="text-sm">What is on screen may be out of date. Changes need a connection.</span>
        </p>
      )}
    </div>
  );
}
