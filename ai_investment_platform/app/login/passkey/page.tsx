"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { AuthCard, FormError, PRIMARY_BTN, SECONDARY_BTN } from "@/components/AuthCard";
import { landingPath, usePasskeySupport, wasCancelled } from "@/lib/passkey";
import { createClient } from "@/lib/supabase/client";

// Shown once after a correct email code. The person is already signed in, and this page
// is not /login, so a refresh keeps them here. Nothing here signs them out.
function PasskeyStep() {
  const router = useRouter();
  const next = landingPath(useSearchParams().get("next"));
  const supported = usePasskeySupport();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  function carryOn() {
    setBusy(true);
    router.replace(next);
    router.refresh();
  }

  async function save() {
    setBusy(true);
    setError("");
    let result: { error: unknown } | null = null;
    try {
      result = await createClient().auth.registerPasskey();
    } catch (e) {
      result = { error: e };
    }
    if (!result.error) return carryOn();
    setBusy(false);
    // Closing the prompt is a choice: say nothing.
    if (!wasCancelled(result.error)) {
      setError("We couldn't save a passkey. You're signed in, so you can carry on and try again later.");
    }
  }

  return (
    <AuthCard title="Log in faster next time" intro="Use your fingerprint, face or screen lock instead of waiting for a code.">
      <div className="space-y-3">
        <FormError message={error} />
        {supported ? (
          <button type="button" disabled={busy} onClick={save} className={PRIMARY_BTN}>
            {busy ? "Saving…" : "Save a passkey"}
          </button>
        ) : null}
        <button type="button" disabled={busy} onClick={carryOn} className={supported ? SECONDARY_BTN : PRIMARY_BTN}>
          {error ? "Carry on" : "Not now"}
        </button>
      </div>
    </AuthCard>
  );
}

export default function PasskeyPage() {
  return (
    <Suspense>
      <PasskeyStep />
    </Suspense>
  );
}
