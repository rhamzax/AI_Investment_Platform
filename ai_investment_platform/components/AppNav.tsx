"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState, useSyncExternalStore } from "react";

import { isAuthPath } from "@/lib/authPaths";
import { createClient } from "@/lib/supabase/client";

const LINKS = [
  { href: "/", label: "Holdings", icon: <path d="M4 11 12 4l8 7v9h-5v-6H9v6H4z" /> },
  { href: "/explore", label: "Explore", icon: <><circle cx="11" cy="11" r="6.5" /><path d="m16 16 4.5 4.5" /></> },
];

const BTN =
  "inline-flex min-h-11 items-center rounded-full px-4 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50";

function useHidden() {
  const pathname = usePathname();
  // The sign-in pages have their own full-page layout.
  return { pathname, hidden: isAuthPath(pathname) || pathname.startsWith("/login") };
}

const isActive = (pathname: string, href: string) =>
  href === "/" ? pathname === "/" : pathname.startsWith(href);

function themeStore(cb: () => void) {
  const o = new MutationObserver(cb);
  o.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  return () => o.disconnect();
}

function ThemeButton() {
  const light = useSyncExternalStore(
    themeStore,
    () => document.documentElement.dataset.theme === "light",
    () => false,
  );
  return (
    <button
      type="button"
      className={`${BTN} bg-action-2 text-action-2-ink hover:bg-action-2-hover`}
      onClick={() => {
        const next = light ? "dark" : "light";
        document.documentElement.dataset.theme = next;
        try {
          localStorage.setItem("theme", next);
        } catch {} // Private mode: the switch still works for this visit.
      }}
    >
      {light ? "Dark mode" : "Light mode"}
    </button>
  );
}

export function TopBar() {
  const { pathname, hidden } = useHidden();
  const router = useRouter();
  const [signingOut, setSigningOut] = useState(false);
  const [signOutError, setSignOutError] = useState("");

  if (hidden) return null;

  async function handleSignOut() {
    setSigningOut(true);
    setSignOutError("");
    const auth = createClient().auth;
    let failed = true;
    try {
      // A global sign-out keeps the session in this browser when the network fails.
      failed = !!(await auth.signOut()).error;
    } catch {}
    if (failed) {
      try {
        // Local scope clears this browser's session before any request is sent.
        failed = !!(await auth.signOut({ scope: "local" })).error;
      } catch {}
    }
    setSigningOut(false);
    if (failed) {
      setSignOutError("Could not sign out. Please try again.");
      return;
    }
    router.replace("/login");
    router.refresh();
  }

  return (
    <header className="mx-auto w-full max-w-[1160px] px-5 min-[900px]:px-10">
      <div className="flex h-[68px] items-center justify-between gap-3 min-[900px]:h-[84px]">
        <Link href="/" className="inline-flex min-h-11 items-center gap-2 text-xl font-bold tracking-tighter">
          <svg viewBox="0 0 24 24" className="h-6 w-6" aria-hidden="true">
            <path d="M12 1.5 22.5 22h-6.2L12 13.2 7.7 22H1.5z" fill="var(--accent)" />
            <circle cx="12" cy="20" r="2.6" fill="var(--warning)" />
          </svg>
          Agentum
        </Link>
        <nav aria-label="Main" className="hidden gap-8 font-medium min-[900px]:flex">
          {LINKS.map((l) => (
            <Link
              key={l.href}
              href={l.href}
              aria-current={isActive(pathname, l.href) ? "page" : undefined}
              className="flex min-h-11 items-center aria-[current]:text-accent"
            >
              {l.label}
            </Link>
          ))}
        </nav>
        <div className="flex items-center gap-1">
          <ThemeButton />
          <button
            type="button"
            onClick={handleSignOut}
            disabled={signingOut}
            className={`${BTN} text-ink-secondary hover:bg-card-hover`}
          >
            {signingOut ? "Signing out…" : "Sign out"}
          </button>
        </div>
      </div>
      {signOutError ? (
        <p role="alert" className="pb-2 text-sm text-critical">
          {signOutError}
        </p>
      ) : null}
    </header>
  );
}

export function BottomTabs() {
  const { pathname, hidden } = useHidden();
  if (hidden) return null;
  return (
    <>
      {/* Keeps the end of every page clear of the fixed tabs. */}
      <div className="h-[calc(80px+env(safe-area-inset-bottom))] min-[900px]:hidden" aria-hidden="true" />
      <nav
        aria-label="Main"
        className="fixed inset-x-0 bottom-0 z-10 grid grid-cols-2 bg-page px-2 pt-1.5 pb-[calc(6px+env(safe-area-inset-bottom))] shadow-[0_-1px_0_var(--border)] min-[900px]:hidden"
      >
        {LINKS.map((l) => {
          const active = isActive(pathname, l.href);
          return (
            <Link
              key={l.href}
              href={l.href}
              aria-current={active ? "page" : undefined}
              className={`flex min-h-[52px] flex-col items-center justify-center gap-0.5 text-xs font-medium ${
                active ? "font-semibold text-accent" : "text-ink-secondary"
              }`}
            >
              <svg viewBox="0 0 24 24" className="h-6 w-6 fill-none stroke-current stroke-2 [stroke-linecap:round] [stroke-linejoin:round]" aria-hidden="true">
                {l.icon}
              </svg>
              {l.label}
            </Link>
          );
        })}
      </nav>
    </>
  );
}
