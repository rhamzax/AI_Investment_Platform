"use client";

import Link from "next/link";
import { useState } from "react";

import {
  AuthCard,
  BUTTON_CLASS,
  FIELD_CLASS,
  FormError,
  FormNotice,
  LINK_CLASS,
} from "@/components/AuthCard";
import { createClient } from "@/lib/supabase/client";

const FOOTER = (
  <>
    Already have an account?{" "}
    <Link href="/login" className={LINK_CLASS}>
      Sign in
    </Link>
  </>
);

export default function SignupPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    const { error } = await createClient().auth.signUp({ email, password });
    setSubmitting(false);
    if (error) {
      // Only say what the user can fix. Never say whether the email is taken.
      setError(
        error.code === "weak_password"
          ? error.message
          : error.status === 429
            ? "Too many attempts. Please wait a few minutes and try again."
            : "Couldn't create the account. Check your details and try again.",
      );
      return;
    }
    // The same message shows whether or not the email already has an account.
    setDone(true);
  }

  if (done) {
    return (
      <AuthCard title="Check your email" footer={FOOTER}>
        <FormNotice message="If this email can be used to sign up, we've sent a confirmation link. Open it to finish creating your account." />
      </AuthCard>
    );
  }

  return (
    <AuthCard
      title="Create your account"
      intro="Describe a trading strategy in plain English and test it with pretend money."
      footer={FOOTER}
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
            Password (at least 8 characters)
          </label>
          <input
            id="password"
            type="password"
            autoComplete="new-password"
            minLength={8}
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className={FIELD_CLASS}
          />
        </div>
        <FormError message={error} />
        <button type="submit" disabled={submitting} className={BUTTON_CLASS}>
          {submitting ? "Creating account…" : "Sign up"}
        </button>
      </form>
    </AuthCard>
  );
}
