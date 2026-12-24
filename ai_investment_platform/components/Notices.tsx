import { APP_SECONDARY } from "@/components/AuthCard";

// Shared loading and error blocks for client-fetched pages. Grey blocks, no invented numbers.
export function Loading({ rows = 4 }: { rows?: number }) {
  return (
    <div aria-busy="true" className="grid gap-3">
      <p className="sr-only" role="status">
        Loading
      </p>
      {Array.from({ length: rows }, (_, k) => (
        <div key={k} className="h-14 animate-pulse rounded-xl bg-neutral-surface" />
      ))}
    </div>
  );
}

export function LoadError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div role="alert" className="grid gap-3 rounded-2xl border border-line bg-card p-5">
      <p>{message}</p>
      <button type="button" onClick={onRetry} className={APP_SECONDARY}>
        Try again
      </button>
    </div>
  );
}
