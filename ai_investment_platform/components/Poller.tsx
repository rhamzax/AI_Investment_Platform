"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

// While a run or test is going, ask the server for fresh rows every 2 s (M1-4 section 2).
export function Poller({ active }: { active: boolean }) {
  const router = useRouter();
  useEffect(() => {
    if (!active) return;
    const id = setInterval(() => router.refresh(), 2000);
    return () => clearInterval(id);
  }, [active, router]);
  return null;
}

// After 20 s from `since` says it is still working; after 60 s switches to the "taking longer" notice.
// The time comes from the row, so leaving and coming back picks up where it was. Starts hidden, so the server and browser agree on the first paint.
export function SlowNotice({ since }: { since: string }) {
  const [now, setNow] = useState(0);
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  const age = now - new Date(since).getTime();
  const slow = age > 60_000;
  return (
    <p role="status" className={`rounded-2xl px-4 py-3 empty:hidden ${slow ? "bg-warning text-warning-ink" : "bg-card"}`}>
      {slow
        ? "Taking longer than usual. You can leave this page. It keeps going and the result will be here when it is done."
        : age > 20_000
          ? "Still working. Nothing is stuck. You can leave this page and come back."
          : ""}
    </p>
  );
}
