"use client";

import Link from "next/link";
import { useRef, useState } from "react";

import { PRIMARY_BTN, SECONDARY_BTN } from "@/components/AuthCard";

const TEXT_BTN = "min-h-11 px-3 font-semibold underline underline-offset-4";

// Paper trading has no backend yet. Every button here says so and changes nothing.
export function PaperActions({ state, strategyId }: { state: "paused_loss" | "waiting_price"; strategyId: string }) {
  const [msg, setMsg] = useState("");
  const sheet = useRef<HTMLDialogElement>(null);
  const none = (what: string) => setMsg(`${what} isn’t built yet. Nothing changed.`);

  return (
    <div className="grid gap-3">
      <p role="status" className="font-semibold empty:hidden">
        {msg}
      </p>
      {state === "paused_loss" ? (
        <>
          <Link href={`/strategies/${strategyId}`} className={`${PRIMARY_BTN} sm:max-w-xs`}>
            Review rules
          </Link>
          <div className="flex flex-wrap gap-2">
            <button type="button" className={TEXT_BTN} onClick={() => sheet.current?.showModal()} aria-haspopup="dialog">
              Resume
            </button>
            <button type="button" className={`${TEXT_BTN} text-critical`} onClick={() => none("Stopping for good")}>
              Stop for good
            </button>
          </div>
        </>
      ) : (
        <button type="button" className={`${SECONDARY_BTN} sm:max-w-xs`} onClick={() => none("Pausing")}>
          Pause
        </button>
      )}

      <dialog
        ref={sheet}
        aria-labelledby="resume-title"
        className="fixed inset-x-0 bottom-0 top-auto m-0 w-full max-w-none rounded-t-3xl bg-card p-4 pb-6 text-ink backdrop:bg-black/50 min-[900px]:m-auto min-[900px]:max-w-md min-[900px]:rounded-3xl"
      >
        <div className="grid gap-4">
          <h2 id="resume-title" className="text-xl font-semibold">
            Resume after a 20% drop?
          </h2>
          <p className="text-ink-secondary">
            The rules haven’t changed, so it will trade the same way. If it falls 20% from today’s value, it pauses again.
          </p>
          <button
            type="button"
            className={SECONDARY_BTN}
            onClick={() => {
              sheet.current?.close();
              none("Resuming");
            }}
          >
            Resume paper trading
          </button>
          <button type="button" className={TEXT_BTN} onClick={() => sheet.current?.close()}>
            Keep it paused
          </button>
        </div>
      </dialog>
    </div>
  );
}
