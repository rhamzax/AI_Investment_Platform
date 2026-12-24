import Link from "next/link";

export const FIELD_CLASS =
  "mt-1 w-full rounded-lg border border-line bg-page px-3 py-2 text-sm outline-none focus:border-accent focus-visible:ring-2 focus-visible:ring-accent";

export const BUTTON_CLASS =
  "w-full rounded-full bg-action px-3.5 py-2 text-xs font-medium text-action-ink transition-colors hover:bg-action-hover disabled:cursor-not-allowed disabled:opacity-50";

// Full-size buttons for the sign-in pages: 44 px or more to tap.
const BIG =
  "flex min-h-[52px] w-full items-center justify-center gap-2.5 rounded-full px-6 font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-50";
export const PRIMARY_BTN = `${BIG} bg-action text-action-ink hover:bg-action-hover`;
export const SECONDARY_BTN = `${BIG} bg-action-2 text-action-2-ink hover:bg-action-2-hover`;

// Buttons inside the app: as wide as their label, 44 px to tap.
const APP =
  "inline-flex min-h-11 w-fit items-center justify-center gap-2 rounded-full px-5 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-50";
export const APP_PRIMARY = `${APP} bg-action text-action-ink hover:bg-action-hover`;
export const APP_SECONDARY = `${APP} border border-line text-ink hover:bg-card-hover`;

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
