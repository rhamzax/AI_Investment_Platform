"use client";

import Link from "next/link";
import { useEffect } from "react";

import { PRIMARY_BTN } from "@/components/AuthCard";

export function PageSkeleton() {
  return (
    <div aria-busy="true" className="mx-auto w-full max-w-[1160px] px-5 py-8 min-[900px]:px-10">
      <p className="sr-only" role="status">
        Loading
      </p>
      <div className="h-10 w-3/4 max-w-md animate-pulse rounded bg-neutral-surface" />
      {/* The shape of a strategies list: three rows with a name, a chip and a small chart. */}
      <div className="mt-6 grid gap-5">
        {[60, 50, 65].map((w) => (
          <div key={w} className="flex items-center gap-3">
            <div className="grid flex-1 gap-2">
              <div className="h-4 animate-pulse rounded bg-neutral-surface" style={{ width: `${w}%` }} />
              <div className="h-3 w-1/4 animate-pulse rounded bg-neutral-surface" />
            </div>
            <div className="h-7 w-[72px] animate-pulse rounded bg-neutral-surface" />
          </div>
        ))}
      </div>
    </div>
  );
}

export function PageError({ error, unstable_retry }: { error: Error & { digest?: string }; unstable_retry: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);
  return (
    <div className="mx-auto grid w-full max-w-[1160px] gap-4 px-5 py-12 min-[900px]:px-10">
      <h1 className="text-3xl font-semibold tracking-tight">We couldn&rsquo;t load this page</h1>
      <p className="max-w-md text-ink-secondary">Our server didn&rsquo;t answer, or your connection dropped. Your data is safe. Try again.</p>
      <button type="button" onClick={() => unstable_retry()} className={`${PRIMARY_BTN} sm:max-w-xs`}>
        Try again
      </button>
      <Link href="/" className="min-h-11 py-2 underline underline-offset-4">
        Go home
      </Link>
    </div>
  );
}
