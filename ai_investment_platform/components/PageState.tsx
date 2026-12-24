"use client";

import Link from "next/link";
import { useEffect } from "react";

import { APP_PRIMARY } from "@/components/AuthCard";

const BONE = "animate-pulse rounded bg-neutral-surface";

// Grey blocks in the shape of the real page, so nothing jumps when it arrives. "list" is rows with a name and a small chart,
// "detail" is a title, a big number, a chart and lines of text, "form" is a title, a text box and a button.
export function PageSkeleton({ shape = "list" }: { shape?: "list" | "detail" | "form" }) {
  return (
    <div aria-busy="true" className="mx-auto w-full max-w-[1160px] px-5 py-8 min-[900px]:px-10">
      <p className="sr-only" role="status">
        Loading
      </p>
      <div className={`h-10 w-3/4 max-w-md ${BONE}`} />
      {shape === "list" ? (
        <div className="mt-6 grid gap-5">
          {[60, 50, 65].map((w) => (
            <div key={w} className="flex items-center gap-3">
              <div className="grid flex-1 gap-2">
                <div className={`h-4 ${BONE}`} style={{ width: `${w}%` }} />
                <div className={`h-3 w-1/4 ${BONE}`} />
              </div>
              <div className={`h-7 w-[72px] ${BONE}`} />
            </div>
          ))}
        </div>
      ) : shape === "detail" ? (
        <div className="mt-6 grid gap-6 min-[900px]:grid-cols-2">
          <div className="grid content-start gap-3">
            {[90, 80, 85, 60].map((w) => (
              <div key={w} className={`h-5 ${BONE}`} style={{ width: `${w}%` }} />
            ))}
          </div>
          <div className="grid content-start gap-3">
            <div className={`h-12 w-1/2 ${BONE}`} />
            <div className={`h-3 w-1/3 ${BONE}`} />
            <div className={`aspect-[8/3] w-full rounded-2xl ${BONE}`} />
          </div>
        </div>
      ) : (
        <div className="mt-6 grid max-w-xl gap-4">
          <div className={`h-4 w-1/3 ${BONE}`} />
          <div className={`h-32 w-full rounded-2xl ${BONE}`} />
          <div className={`h-12 w-48 rounded-full ${BONE}`} />
        </div>
      )}
    </div>
  );
}

export const DetailSkeleton = () => <PageSkeleton shape="detail" />;
export const FormSkeleton = () => <PageSkeleton shape="form" />;

export function PageError({ error, unstable_retry }: { error: Error & { digest?: string }; unstable_retry: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);
  return (
    <div className="mx-auto grid w-full max-w-5xl gap-4 px-5 py-6 text-sm min-[900px]:px-6 min-[900px]:py-12">
      <h1 className="text-2xl font-semibold tracking-tight">We couldn&rsquo;t load this page</h1>
      <p className="max-w-md text-ink-secondary">Our server didn&rsquo;t answer, or your connection dropped. Your data is safe. Try again.</p>
      <button type="button" onClick={() => unstable_retry()} className={`${APP_PRIMARY}`}>
        Try again
      </button>
      <Link href="/" className="min-h-11 py-2 underline underline-offset-4">
        Go home
      </Link>
    </div>
  );
}
