import { useSyncExternalStore } from "react";

import { safeNext } from "@/lib/authPaths";
import { isInAppBrowser } from "@/lib/inAppBrowser";

const noop = () => () => {};

// Where to go after sign-in. The passkey step lives under /login, so never land back on it.
export function landingPath(next: string | null): string {
  const n = safeNext(next);
  return n.startsWith("/login") ? "/" : n;
}

// Passkeys need the browser API, and do not work inside other apps' browsers.
// A home-screen app is not an in-app browser.
export function usePasskeySupport(): boolean {
  return useSyncExternalStore(
    noop,
    () => {
      const standalone =
        (navigator as Navigator & { standalone?: boolean }).standalone === true ||
        matchMedia("(display-mode: standalone)").matches;
      return (
        typeof window.PublicKeyCredential !== "undefined" &&
        (standalone || !isInAppBrowser(navigator.userAgent))
      );
    },
    () => false,
  );
}

// Closing the browser's passkey prompt is a choice, not a failure.
export function wasCancelled(error: unknown): boolean {
  const e = error as { name?: string; code?: string; cause?: { name?: string } } | null;
  const names = [e?.name, e?.cause?.name];
  return names.includes("NotAllowedError") || names.includes("AbortError") || e?.code === "ERROR_CEREMONY_ABORTED";
}
