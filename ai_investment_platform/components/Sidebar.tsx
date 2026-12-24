"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";

import { isAuthPath } from "@/lib/authPaths";
import { createClient } from "@/lib/supabase/client";

const LINKS = [
  { href: "/", label: "Holdings" },
  { href: "/explore", label: "Explore" },
];

export function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();
  const [signingOut, setSigningOut] = useState(false);
  const [signOutError, setSignOutError] = useState("");

  if (isAuthPath(pathname)) return null;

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
    <aside className="flex w-full shrink-0 flex-col border-b border-line px-4 py-4 md:h-screen md:w-56 md:border-b-0 md:border-r md:py-6">
      <div className="flex items-center justify-between gap-4 md:block">
        <Link href="/" className="flex items-center gap-2 px-2">
          <span className="h-2 w-2 rounded-full bg-accent" />
          <span className="text-sm font-semibold tracking-tight">Agentum</span>
        </Link>

        <nav className="flex gap-1 md:mt-8 md:flex-col">
          {LINKS.map((link) => {
            const active = link.href === "/" ? pathname === "/" : pathname.startsWith(link.href);
            return (
              <Link
                key={link.href}
                href={link.href}
                className={`rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  active
                    ? "bg-neutral-surface text-ink"
                    : "text-ink-secondary hover:bg-card-hover"
                }`}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>
      </div>

      <p className="mt-auto hidden px-2 text-xs text-ink-muted md:block">Bull vs. Bear research</p>
      <button
        type="button"
        onClick={handleSignOut}
        disabled={signingOut}
        className="mt-3 rounded-lg px-3 py-2 text-left text-sm font-medium text-ink-secondary transition-colors hover:bg-card-hover focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-50 md:mt-4"
      >
        {signingOut ? "Signing out…" : "Sign out"}
      </button>
      {signOutError ? (
        <p role="alert" className="mt-2 px-3 text-xs text-ink-secondary">
          {signOutError}
        </p>
      ) : null}
    </aside>
  );
}
