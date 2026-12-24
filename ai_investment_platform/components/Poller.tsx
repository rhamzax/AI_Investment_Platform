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

// Appears 60 s after `since`. Starts hidden, so the server and browser agree on the first paint.
export function SlowNotice({ since }: { since: string }) {
  const [now, setNow] = useState(0);
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  return (
    <p role="status" className="rounded-2xl bg-warning px-4 py-3 text-warning-ink empty:hidden">
      {now - new Date(since).getTime() > 60_000
        ? "Taking longer than usual. You can leave this page. It keeps going and the result will be here when it is done."
        : ""}
    </p>
  );
}
