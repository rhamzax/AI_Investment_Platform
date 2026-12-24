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
  <Link href="/login" className={LINK_CLASS}>
    Back to sign in
  </Link>
);

export default function ResetPasswordPage() {
  const [email, setEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    const { error } = await createClient().auth.resetPasswordForEmail(email);
    setSubmitting(false);
    if (error?.status === 429) {
      setError("Too many attempts. Please wait a few minutes and try again.");
      return;
    }
    // Any other result looks the same, so this page never says whether an account exists.
    setDone(true);
  }

  if (done) {
    return (
      <AuthCard title="Check your email" footer={FOOTER}>
        <FormNotice message="If an account exists for that email, we've sent a link to reset the password." />
      </AuthCard>
    );
  }

  return (
    <AuthCard
      title="Reset your password"
      intro="Enter your email and we'll send you a link."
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
        <FormError message={error} />
        <button type="submit" disabled={submitting} className={BUTTON_CLASS}>
          {submitting ? "Sending…" : "Send reset link"}
        </button>
      </form>
    </AuthCard>
  );
}
