"use client";

import { useSignOut } from "@/components/AppNav";
import { SECONDARY_BTN } from "@/components/AuthCard";

export function SignOutButton() {
  const { signingOut, error, signOut } = useSignOut();
  return (
    <div className="grid gap-2">
      <button type="button" onClick={signOut} disabled={signingOut} className={`${SECONDARY_BTN} sm:max-w-xs`}>
        {signingOut ? "Signing out…" : "Sign out"}
      </button>
      <p role="alert" className="text-sm text-critical empty:hidden">
        {error}
      </p>
    </div>
  );
}
