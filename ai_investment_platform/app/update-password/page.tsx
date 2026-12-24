"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { AuthCard, BUTTON_CLASS, FIELD_CLASS, FormError, LINK_CLASS } from "@/components/AuthCard";
import { createClient } from "@/lib/supabase/client";

export default function UpdatePasswordPage() {
  const router = useRouter();
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    const { error } = await createClient().auth.updateUser({ password });
    if (error) {
      setError(
        error.code === "weak_password" || error.code === "same_password"
          ? error.message
          : "Couldn't update the password. The link may have expired: request a new one.",
      );
      setSubmitting(false);
      return;
    }
    router.replace("/");
    router.refresh();
  }

  return (
    <AuthCard
      title="Choose a new password"
      footer={
        <Link href="/reset-password" className={LINK_CLASS}>
          Request a new link
        </Link>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-3">
        <div>
          <label htmlFor="password" className="text-xs text-ink-muted">
            New password (at least 8 characters)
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
          {submitting ? "Saving…" : "Save password"}
        </button>
      </form>
    </AuthCard>
  );
}
