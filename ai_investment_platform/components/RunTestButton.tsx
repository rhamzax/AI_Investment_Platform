"use client";

import { Play } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { PRIMARY_BTN } from "@/components/AuthCard";
import { detailText, NETWORK_ERROR, postJson } from "@/lib/m1Api";

export function RunTestButton({
  versionId,
  strategyId,
  version,
  sample,
  label = "Run the test",
}: {
  versionId: string;
  strategyId: string;
  version: number;
  sample: boolean;
  label?: string;
}) {
  const router = useRouter();
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  async function run() {
    setError("");
    setSending(true);
    const open = (id: string) => router.push(`/strategies/${strategyId}/v/${version}?test=${encodeURIComponent(id)}`);
    if (sample) {
      router.push(`/strategies/${strategyId}/v/${version}`);
      return;
    }
    try {
      const { status, data } = await postJson("/backtests", { strategy_version_id: versionId });
      // A double click or a second tab gets 409 plus the running test's id: open that one.
      if ((status === 202 || status === 409) && typeof data.backtest_id === "string") {
        open(data.backtest_id);
        return;
      }
      setError(detailText(data, "We couldn't start the test. Try again."));
    } catch {
      setError(NETWORK_ERROR);
    }
    setSending(false);
  }

  return (
    <div className="grid gap-2">
      <button type="button" onClick={run} disabled={sending} className={`${PRIMARY_BTN} sm:max-w-xs`}>
        <Play size={20} strokeWidth={2} aria-hidden="true" />
        {sending ? "Starting…" : label}
      </button>
      <p role="alert" className="font-semibold text-critical empty:hidden">
        {error}
      </p>
    </div>
  );
}
