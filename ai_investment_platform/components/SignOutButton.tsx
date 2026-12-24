"use client";

import { useSignOut } from "@/components/AppNav";
import { APP_SECONDARY } from "@/components/AuthCard";

export function SignOutButton() {
  const { signingOut, error, signOut } = useSignOut();
  return (
    <div className="grid gap-2">
      <button type="button" onClick={signOut} disabled={signingOut} className={`${APP_SECONDARY}`}>
        {signingOut ? "Signing out…" : "Sign out"}
      </button>
      <p role="alert" className="text-sm text-critical empty:hidden">
        {error}
      </p>
    </div>
  );
}
