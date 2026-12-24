"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Rules } from "@/components/Rules";

const STEPS = [
  { name: "Read your idea", doing: "Finding what you want to buy and when you want to sell." },
  { name: "Choosing the stocks", doing: "Picking the stocks the rules will trade." },
  { name: "Writing the rules", doing: "Writing the buy and sell rules in plain English." },
  { name: "Checking the rules", doing: "Making sure every rule is one we can test." },
];

// A ring that turns while something is happening. Still arc with reduced motion.
export function Ring({ className = "size-7" }: { className?: string }) {
  return (
    <svg viewBox="0 0 28 28" className={className} aria-hidden="true">
      <circle cx="14" cy="14" r="11" fill="none" strokeWidth="3" className="stroke-neutral-surface" />
      <circle cx="14" cy="14" r="11" fill="none" strokeWidth="3" strokeLinecap="round" strokeDasharray="22 70" className="ring stroke-accent" />
    </svg>
  );
}

function Tick() {
  return (
    <svg viewBox="0 0 28 28" className="size-7" aria-hidden="true">
      <circle cx="14" cy="14" r="14" className="fill-ink" />
      <path d="M8 14.5 12.2 18.7 20 10" pathLength="1" fill="none" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" className="tick stroke-page" />
    </svg>
  );
}

// `step` is the row's own number (1 to 4). Steps before it are done. 5 means all four are done. Nothing is ticked on a guess.
export function StepList({ step }: { step: number }) {
  const current = STEPS[step - 1];
  return (
    <div className="grid gap-4">
      {/* One status line, so a screen reader hears each step once. The list below is not announced. */}
      <p role="status" className="sr-only">
        {current ? `Step ${step} of 4: ${current.name}. ${current.doing}` : "All four steps are done."}
      </p>
      <ol className="grid gap-4" aria-label="Progress">
        {STEPS.map((s, i) => {
          const state = i + 1 < step ? "done" : i + 1 === step ? "now" : "later";
          return (
            <li key={s.name} aria-current={state === "now" ? "step" : undefined} className={`flex items-center gap-3 ${state === "later" ? "text-ink-secondary" : ""}`}>
              {state === "done" ? (
                <Tick />
              ) : state === "now" ? (
                <Ring />
              ) : (
                <span aria-hidden="true" className="flex size-7 shrink-0 items-center justify-center rounded-full bg-neutral-surface text-sm">
                  {i + 1}
                </span>
              )}
              <span className="grid">
                <span className={state === "now" ? "font-semibold" : ""}>
                  {s.name}
                  <span className="sr-only">{state === "done" ? ", done" : state === "now" ? ", working" : ", waiting"}</span>
                </span>
                {state === "now" ? <span className="text-sm text-ink-secondary">{s.doing}</span> : null}
              </span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

// The honest state when the row only says "running": one moving ring, no step ticked, no percentage.
export function WorkingOnIt({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex items-center gap-3">
      <Ring />
      <p role="status">{children}</p>
    </div>
  );
}

// Development only: plays the four steps on a timer so the animation can be watched. Not a real run.
export function SampleBuild({ rulesText }: { rulesText: string }) {
  const [step, setStep] = useState(1);
  useEffect(() => {
    if (step > 4) return;
    const id = setTimeout(() => setStep((s) => s + 1), 3000);
    return () => clearTimeout(id);
  }, [step]);

  if (step <= 4) return <StepList step={step} />;
  return (
    <section className="grid gap-5">
      <StepList step={5} />
      <div className="rounded-2xl bg-card p-5">
        <Rules text={rulesText} reveal />
      </div>
      <Link href="/new?run=sample-working" className="min-h-11 py-2 underline underline-offset-4">
        Play it again
      </Link>
    </section>
  );
}
