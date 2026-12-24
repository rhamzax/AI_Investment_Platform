"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState, useSyncExternalStore } from "react";

import { AuthCard, FormError, FormNotice } from "@/components/AuthCard";
import { safeNext } from "@/lib/authPaths";
import { isInAppBrowser } from "@/lib/inAppBrowser";
import { createClient } from "@/lib/supabase/client";

// Only shown when the provider is switched on in Supabase (see NEXT_PUBLIC_APPLE_SIGN_IN).
const APPLE_ON = process.env.NEXT_PUBLIC_APPLE_SIGN_IN === "1";
const RESEND_SECONDS = 60;

// 16 px text stops iOS zooming into the field. 44 px high for touch.
const INPUT = "mt-1 min-h-11 w-full rounded-lg border border-line bg-page px-3 text-base outline-none focus:border-accent focus-visible:ring-2 focus-visible:ring-accent";
const BTN = "flex min-h-11 w-full items-center justify-center rounded-full px-4 text-sm font-medium transition-opacity hover:opacity-90 focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-page disabled:cursor-not-allowed disabled:opacity-50";
const PRIMARY = `${BTN} bg-ink text-page`;
const SECONDARY = `${BTN} border border-line bg-card text-ink`;

// Fixed messages only. Nothing from the URL is shown.
const URL_ERRORS: Record<string, string> = {
  cancelled: "Sign-in was cancelled.",
  signin: "Sign-in didn't finish. Try again or use email.",
  link: "That sign-in didn't work. Try again or ask for a new code.",
};

const noop = () => () => {};

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNext(params.get("next"));
  const ua = useSyncExternalStore(noop, () => navigator.userAgent, () => "");
  // A home-screen app is not an in-app browser.
  const standalone = useSyncExternalStore(
    noop,
    () =>
      (navigator as Navigator & { standalone?: boolean }).standalone === true ||
      matchMedia("(display-mode: standalone)").matches,
    () => false,
  );
  const inApp = !standalone && isInAppBrowser(ua);

  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [step, setStep] = useState<"email" | "code">("email");
  const [busy, setBusy] = useState(false);
  const [oauthBusy, setOauthBusy] = useState(false);
  const [resendAt, setResendAt] = useState(0);
  const [now, setNow] = useState(0);
  const [copied, setCopied] = useState(false);
  const urlError = params.get("error") ?? "";
  const [error, setError] = useState(Object.hasOwn(URL_ERRORS, urlError) ? URL_ERRORS[urlError] : "");

  // Back from Google restores this page from the cache with oauthBusy still true.
  useEffect(() => {
    const onShow = (e: PageTransitionEvent) => {
      if (e.persisted) setOauthBusy(false);
    };
    window.addEventListener("pageshow", onShow);
    return () => window.removeEventListener("pageshow", onShow);
  }, []);

  useEffect(() => {
    if (!resendAt) return;
    const t = setInterval(() => setNow(Date.now()), 500);
    return () => clearInterval(t);
  }, [resendAt]);
  const wait = Math.max(0, Math.ceil((resendAt - now) / 1000));

  async function oauth(provider: "google" | "apple") {
    setOauthBusy(true);
    setError("");
    const { error } = await createClient().auth.signInWithOAuth({
      provider,
      options: { redirectTo: `${location.origin}/auth/confirm?next=${encodeURIComponent(next)}` },
    });
    // On success the browser leaves the page: keep both buttons disabled.
    if (error) {
      setError("Sign-in didn't finish. Try again or use email.");
      setOauthBusy(false);
    }
  }

  async function sendCode(e?: React.FormEvent) {
    e?.preventDefault();
    if (busy || (step === "code" && wait > 0)) return;
    setBusy(true);
    setError("");
    const { error } = await createClient().auth.signInWithOtp({ email: email.trim() });
    setBusy(false);
    if (error) {
      // Same wording for every cause, so nobody can tell whether an account exists.
      setError(
        error.status === 429 || /rate_limit/.test(error.code ?? "")
          ? "Too many requests. Wait a minute and try again."
          : "We couldn't send a code. Check the address and try again.",
      );
      return;
    }
    setCode("");
    setStep("code");
    setNow(Date.now());
    setResendAt(Date.now() + RESEND_SECONDS * 1000);
  }

  async function verify(e: React.FormEvent) {
    e.preventDefault();
    if (busy) return;
    if (code.length !== 6) {
      setError("Enter the 6-digit code.");
      return;
    }
    setBusy(true);
    setError("");
    const { error } = await createClient().auth.verifyOtp({ email: email.trim(), token: code, type: "email" });
    if (error) {
      setError(
        error.status === 429 || /rate_limit/.test(error.code ?? "")
          ? "Too many attempts. Wait a few minutes, then ask for a new code."
          : "That code is wrong or has expired. Check it, or ask for a new one.",
      );
      setBusy(false);
      return;
    }
    // Leave the button disabled: the page is about to change.
    router.replace(next);
    router.refresh();
  }

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(location.href);
      setCopied(true);
    } catch {
      setError("Couldn't copy. Copy the address from the menu instead.");
    }
  }

  const emailForm =
    step === "email" ? (
      <form onSubmit={sendCode} className="space-y-3">
        <div>
          <label htmlFor="email" className="text-xs text-ink-muted">Email</label>
          <input
            id="email" type="email" autoComplete="email" inputMode="email" required
            value={email} onChange={(e) => setEmail(e.target.value)} className={INPUT}
          />
        </div>
        <button type="submit" disabled={busy || oauthBusy} className={PRIMARY}>
          {busy ? "Sending…" : "Email me a code"}
        </button>
      </form>
    ) : (
      <form onSubmit={verify} className="space-y-3">
        <FormNotice message={`We sent a 6-digit code to ${email.trim()}. It can take a minute.`} />
        <div>
          <label htmlFor="code" className="text-xs text-ink-muted">6-digit code</label>
          <input
            id="code" type="text" autoComplete="one-time-code" inputMode="numeric" pattern="[0-9]*"
            maxLength={6} required autoFocus value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
            className={`${INPUT} tracking-[0.4em]`}
          />
        </div>
        <button type="submit" disabled={busy} className={PRIMARY}>
          {busy ? "Checking…" : "Sign in"}
        </button>
        <button type="button" onClick={() => sendCode()} disabled={busy || wait > 0} className={SECONDARY}>
          {wait > 0 ? `Send a new code in ${wait}s` : "Send a new code"}
        </button>
        <button type="button" onClick={() => { setStep("email"); setError(""); }} disabled={busy} className={`${BTN} text-ink-secondary underline underline-offset-2`}>
          Use a different email
        </button>
      </form>
    );

  const path = ua ? `${location.host}${location.pathname}${location.search}` : "";
  const android = /Android/i.test(ua);

  return (
    <AuthCard
      title="Sign in or sign up"
      intro="One screen for both. No password."
      footer="Simulated trading only. No real money."
    >
      <div className="space-y-3">
        {inApp ? null : (
          <>
            <button type="button" disabled={oauthBusy || busy} onClick={() => oauth("google")} className={SECONDARY}>
              Continue with Google
            </button>
            {APPLE_ON ? (
              <button type="button" disabled={oauthBusy || busy} onClick={() => oauth("apple")} className={SECONDARY}>
                Continue with Apple
              </button>
            ) : null}
            <p className="text-center text-xs text-ink-muted">or</p>
          </>
        )}
        <FormError message={error} />
        {emailForm}
        {inApp ? (
          <div className="space-y-2 rounded-lg bg-neutral-surface px-3 py-3 text-sm text-ink-secondary">
            <p>Google and Apple sign-in don&apos;t work in this app&apos;s browser. Use the email code, or open this page in your browser.</p>
            {android ? (
              <a href={`intent://${path}#Intent;scheme=https;end`} className="flex min-h-11 items-center font-medium text-ink underline underline-offset-2">
                Open in your browser
              </a>
            ) : (
              <>
                <p>Tap ••• then Open in Safari.</p>
                <button type="button" onClick={copyLink} className={SECONDARY}>
                  {copied ? "Link copied" : "Copy link"}
                </button>
              </>
            )}
          </div>
        ) : null}
        <p className="text-center text-xs text-ink-muted">Use the same email each time to keep one account.</p>
      </div>
    </AuthCard>
  );
}

export default function LoginPage() {
  // useSearchParams needs a Suspense boundary at build time.
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}
