"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState, useSyncExternalStore } from "react";

import { FormError, FormNotice, PRIMARY_BTN, SECONDARY_BTN } from "@/components/AuthCard";
import { isInAppBrowser } from "@/lib/inAppBrowser";
import { landingPath, usePasskeySupport, wasCancelled } from "@/lib/passkey";
import { createClient } from "@/lib/supabase/client";

// Both are off unless switched on here and in Supabase.
const GOOGLE_ON = process.env.NEXT_PUBLIC_GOOGLE_SIGN_IN === "1";
const APPLE_ON = process.env.NEXT_PUBLIC_APPLE_SIGN_IN === "1";
const RESEND_SECONDS = 60;
// Supabase codes are 6 to 10 digits, set in its dashboard.
const CODE_MIN = 6;
const CODE_MAX = 10;
const EMAIL_OK = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

// 16 px text stops iOS zooming into the field. 52 px high for touch.
const INPUT =
  "mt-2 min-h-[52px] w-full rounded-[14px] border-[1.5px] border-field-edge bg-page px-4 text-base placeholder:text-ink-secondary aria-[invalid=true]:border-critical";
const LINK = "inline-flex min-h-11 items-center font-semibold underline underline-offset-4";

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
  const next = landingPath(params.get("next"));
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
  const passkeys = usePasskeySupport();

  const [email, setEmail] = useState("");
  const [emailError, setEmailError] = useState("");
  const [code, setCode] = useState("");
  const [step, setStep] = useState<"email" | "code">("email");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [oauthBusy, setOauthBusy] = useState(false);
  const [resendAt, setResendAt] = useState(0);
  const [now, setNow] = useState(0);
  const [copied, setCopied] = useState(false);
  const urlError = params.get("error") ?? "";
  const [error, setError] = useState(Object.hasOwn(URL_ERRORS, urlError) ? URL_ERRORS[urlError] : "");
  const off = busy || oauthBusy;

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

  async function passkeySignIn() {
    setBusy(true);
    setError("");
    let failure: unknown = null;
    try {
      failure = (await createClient().auth.signInWithPasskey()).error;
    } catch (e) {
      failure = e;
    }
    if (!failure) {
      // Leave the button disabled: the page is about to change.
      router.replace(next);
      router.refresh();
      return;
    }
    setBusy(false);
    // Closing the prompt is a choice: say nothing.
    if (!wasCancelled(failure)) setError("That passkey didn't work. Try again, or use an email code.");
  }

  function emailIsOk() {
    const ok = EMAIL_OK.test(email.trim());
    setEmailError(ok ? "" : "Enter an email address, like name@example.com");
    if (!ok) document.getElementById("email")?.focus();
    return ok;
  }

  // For a code that was already emailed, so the send limit never leaves someone stuck.
  function haveCode() {
    if (!emailIsOk()) return;
    setError("");
    setCode("");
    setSent(false);
    setStep("code");
  }

  async function sendCode(e?: React.FormEvent) {
    e?.preventDefault();
    if (busy || (step === "code" && wait > 0) || !emailIsOk()) return;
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
    setSent(true);
    setStep("code");
    setNow(Date.now());
    setResendAt(Date.now() + RESEND_SECONDS * 1000);
  }

  async function verify(e: React.FormEvent) {
    e.preventDefault();
    if (busy) return;
    if (code.length < CODE_MIN) {
      setError("Enter the whole code from the email.");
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
    // Signed in. Offer a passkey once on a page that stays open on refresh, or go straight on.
    // Leave the button disabled: the page is about to change.
    router.replace(passkeys ? `/login/passkey?next=${encodeURIComponent(next)}` : next);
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

  const showOauth = !inApp && (GOOGLE_ON || APPLE_ON);
  const above = passkeys || showOauth;

  const emailForm =
    step === "email" ? (
      <form onSubmit={sendCode} noValidate>
        <label htmlFor="email" className="block font-medium">Email</label>
        <input
          id="email" name="email" type="email" autoComplete="email" inputMode="email"
          placeholder="name@example.com" value={email}
          onChange={(e) => setEmail(e.target.value)} className={INPUT}
          aria-invalid={emailError ? true : undefined} aria-describedby="email-error"
        />
        <p id="email-error" role="alert" className="mt-2 text-[0.9375rem] text-critical empty:hidden">{emailError}</p>
        <button type="submit" disabled={off} className={`mt-3 ${above ? SECONDARY_BTN : PRIMARY_BTN}`}>
          {busy ? "Sending…" : "Email me a code"}
        </button>
        <button type="button" onClick={haveCode} disabled={off} className={`${LINK} mt-1 w-full justify-center font-medium`}>
          I already have a code
        </button>
      </form>
    ) : (
      <form onSubmit={verify} className="space-y-3">
        <FormNotice message={`${sent ? "We sent a code to" : "Enter the newest code we sent to"} ${email.trim()}.${sent ? " It can take a minute." : ""}`} />
        <div>
          <label htmlFor="code" className="block font-medium">Code from the email</label>
          <input
            id="code" type="text" autoComplete="one-time-code" inputMode="numeric" pattern="[0-9]*"
            maxLength={CODE_MAX} required autoFocus value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, CODE_MAX))}
            className={`${INPUT} tracking-[0.4em]`}
          />
        </div>
        <button type="submit" disabled={busy} className={PRIMARY_BTN}>
          {busy ? "Checking…" : "Sign in"}
        </button>
        <button type="button" onClick={() => sendCode()} disabled={busy || wait > 0} className={SECONDARY_BTN}>
          {wait > 0 ? `Send a new code in ${wait}s` : "Send a new code"}
        </button>
        <button type="button" onClick={() => { setStep("email"); setError(""); }} disabled={busy} className={`${LINK} w-full justify-center font-medium`}>
          Use a different email
        </button>
      </form>
    );

  const path = ua ? `${location.host}${location.pathname}${location.search}` : "";
  const android = /Android/i.test(ua);
  const names = new Intl.ListFormat("en").format(["Passkey", ...(GOOGLE_ON ? ["Google"] : []), ...(APPLE_ON ? ["Apple"] : [])]);

  return (
    <div className="grid min-h-dvh grid-rows-[min(32dvh,300px)_1fr] min-[900px]:grid-cols-2 min-[900px]:grid-rows-1">
      <div
        className="assay"
        role="img"
        aria-label="A 16th-century woodcut of a master testing molten silver at a furnace while an assistant wheels in more ore"
      />
      <div className="flex flex-col px-6 pb-7 pt-4 min-[900px]:justify-center">
        <div className="mx-auto w-full max-w-[400px]">
          <p className="inline-flex min-h-11 items-center gap-2 text-xl font-bold tracking-tighter">
            <svg viewBox="0 0 24 24" className="h-6 w-6" aria-hidden="true">
              <path d="M12 1.5 22.5 22h-6.2L12 13.2 7.7 22H1.5z" fill="var(--accent)" />
              <circle cx="12" cy="20" r="2.6" fill="var(--warning)" />
            </svg>
            Agentum
          </p>
          <h1 className="mb-2 mt-2 text-balance text-[2.375rem] font-semibold leading-[1.08] tracking-tight min-[900px]:mb-3 min-[900px]:mt-5 min-[900px]:text-[3.5rem]">
            Test it before you trust it
          </h1>
          <p className="mb-5 text-ink-secondary">
            Describe a trading idea. We test it on years of real prices, then tell you what held up and what didn’t.
          </p>
          <div className="space-y-3">
            {step === "email" && passkeys ? (
              <button type="button" disabled={off} onClick={passkeySignIn} className={PRIMARY_BTN}>
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <circle cx="8" cy="8" r="5" /><path d="m11.6 11.6 8.9 8.9M17 17l2.5-2.5M14 14l2-2" />
                </svg>
                {busy ? "Waiting for your passkey…" : "Log in with a passkey"}
              </button>
            ) : null}
            {step === "email" && showOauth ? (
              <>
                {GOOGLE_ON ? (
                  <button type="button" disabled={off} onClick={() => oauth("google")} className={SECONDARY_BTN}>
                    Continue with Google
                  </button>
                ) : null}
                {APPLE_ON ? (
                  <button type="button" disabled={off} onClick={() => oauth("apple")} className={SECONDARY_BTN}>
                    Continue with Apple
                  </button>
                ) : null}
              </>
            ) : null}
            {step === "email" && above ? <p className="py-1 text-center text-ink-secondary">or</p> : null}
            <FormError message={error} />
            {emailForm}
            {inApp ? (
              <div className="space-y-2 rounded-lg bg-neutral-surface px-3 py-3 text-sm text-ink-secondary">
                <p>{names} sign-in doesn&apos;t work in this app&apos;s browser. Use the email code, or open this page in your browser.</p>
                {android ? (
                  <a href={`intent://${path}#Intent;scheme=https;end`} className={`${LINK} text-ink`}>
                    Open in your browser
                  </a>
                ) : (
                  <>
                    <p>Tap ••• then Open in Safari.</p>
                    <button type="button" onClick={copyLink} className={SECONDARY_BTN}>
                      {copied ? "Link copied" : "Copy link"}
                    </button>
                  </>
                )}
              </div>
            ) : null}
          </div>
          <p className="mt-4 text-ink">New here? Enter your email and we&apos;ll set up your account.</p>
          <p className="mt-3 text-sm text-ink-secondary">Simulated results, not investment advice. No real money.</p>
        </div>
      </div>
    </div>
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
