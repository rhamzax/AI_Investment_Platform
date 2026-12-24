import Link from "next/link";

export const FIELD_CLASS =
  "mt-1 w-full rounded-lg border border-line bg-page px-3 py-2 text-sm outline-none focus:border-accent focus-visible:ring-2 focus-visible:ring-accent";

export const BUTTON_CLASS =
  "w-full rounded-full bg-ink px-3.5 py-2 text-xs font-medium text-page transition-opacity hover:opacity-90 focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-page disabled:cursor-not-allowed disabled:opacity-50";

export const LINK_CLASS = "font-medium text-ink underline underline-offset-2 hover:text-ink-secondary";

// Shared frame for the sign-up, sign-in and password pages.
export function AuthCard({
  title,
  intro,
  children,
  footer,
}: {
  title: string;
  intro?: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
}) {
  return (
    <div className="flex min-h-screen items-center justify-center px-4 py-10">
      <div className="w-full max-w-sm rounded-2xl border border-line bg-card p-6 shadow-lg">
        <Link href="/" className="flex items-center gap-2">
          <span className="h-2 w-2 rounded-full bg-accent" aria-hidden="true" />
          <span className="text-sm font-semibold tracking-tight">Agentum</span>
        </Link>
        <h1 className="mt-5 text-xl font-semibold tracking-tight">{title}</h1>
        {intro ? <p className="mt-1 text-sm text-ink-secondary">{intro}</p> : null}
        <div className="mt-5">{children}</div>
        {footer ? <p className="mt-5 text-center text-xs text-ink-muted">{footer}</p> : null}
      </div>
    </div>
  );
}

// Errors are announced to screen readers as soon as they appear.
export function FormError({ message }: { message: string }) {
  return message ? (
    <p role="alert" className="text-xs text-critical">
      {message}
    </p>
  ) : null;
}

export function FormNotice({ message }: { message: string }) {
  return (
    <p role="status" className="rounded-lg bg-neutral-surface px-3 py-2 text-sm text-ink-secondary">
      {message}
    </p>
  );
}
