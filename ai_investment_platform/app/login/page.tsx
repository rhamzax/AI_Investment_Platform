"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { AuthCard, BUTTON_CLASS, FIELD_CLASS, FormError, LINK_CLASS } from "@/components/AuthCard";
import { createClient } from "@/lib/supabase/client";

function LoginForm() {
  const router = useRouter();
  const linkFailed = useSearchParams().get("error") === "link";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(
    linkFailed ? "That link is invalid or has expired. Sign in, or request a new one." : "",
  );

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    const { error } = await createClient().auth.signInWithPassword({ email, password });
    if (error) {
      setError(
        error.code === "email_not_confirmed"
          ? "Confirm your email first: open the link we sent you."
          : "Incorrect email or password.",
      );
      setSubmitting(false);
      return;
    }
    // Leave the button disabled: the page is about to change.
    router.replace("/");
    router.refresh();
  }

  return (
    <AuthCard
      title="Sign in"
      footer={
        <>
          No account?{" "}
          <Link href="/signup" className={LINK_CLASS}>
            Sign up
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-3">
        <div>
          <label htmlFor="email" className="text-xs text-ink-muted">
            Email
          </label>
          <input
            id="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className={FIELD_CLASS}
          />
        </div>
        <div>
          <label htmlFor="password" className="text-xs text-ink-muted">
            Password
          </label>
          <input
            id="password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className={FIELD_CLASS}
          />
        </div>
        <FormError message={error} />
        <button type="submit" disabled={submitting} className={BUTTON_CLASS}>
          {submitting ? "Signing in…" : "Sign in"}
        </button>
        <p className="text-center text-xs">
          <Link href="/reset-password" className={LINK_CLASS}>
            Forgot your password?
          </Link>
        </p>
      </form>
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
