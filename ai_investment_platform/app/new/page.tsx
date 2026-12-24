import Link from "next/link";
import { notFound } from "next/navigation";

import { AnswersForm } from "@/components/AnswersForm";
import { PRIMARY_BTN, SECONDARY_BTN } from "@/components/AuthCard";
import { IdeaForm, type Blocked } from "@/components/IdeaForm";
import { Poller, SlowNotice } from "@/components/Poller";
import { Rules } from "@/components/Rules";
import { RunTestButton } from "@/components/RunTestButton";
import { Disclaimer, SampleLabel } from "@/components/SampleLabel";
import { fetchAgentRun, fetchVersionById, SAMPLES_ON } from "@/lib/queries";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

const STEPS = ["Read your idea", "Choosing the stocks", "Writing the rules", "Checking the rules"];

const H1 ="text-4xl font-semibold leading-tight tracking-tight min-[900px]:text-6xl";

export default async function NewPage({
  searchParams,
}: {
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  if (!SAMPLES_ON) notFound(); // until the backend is ready
  const { run: runId, sample } = await searchParams;
  const supabase = await createClient();

  // The run id is in the address, so a reload comes back to the same state.
  const run = typeof runId === "string" ? await fetchAgentRun(supabase, runId) : null;
  if (typeof runId === "string" && !run) notFound();
  const version = run?.status === "done" && run.strategy_version_id ? await fetchVersionById(supabase, run.strategy_version_id) : null;
  // ?sample=limit and ?sample=paused show the two banners that really come from a failed POST.
  const blocked: Blocked = sample === "limit" || sample === "paused" ? sample : null;

  let body: React.ReactNode;
  let title = "What do you want to test?";

  if (!run) {
    body = <IdeaForm blocked={blocked} sample={SAMPLES_ON} />;
  } else if (run.status === "running") {
    title = "The Strategist is working";
    body = (
      <section className="grid gap-5">
        <Poller active />
        {run.step ? (
          <ol className="grid gap-4" aria-label="Progress">
            {STEPS.map((label, i) => {
              const state = i + 1 < run.step! ? "done" : i + 1 === run.step ? "now" : "later";
              return (
                <li key={label} aria-current={state === "now" ? "step" : undefined} className={`flex items-center gap-3 ${state === "later" ? "text-ink-secondary" : ""} ${state === "now" ? "font-semibold" : ""}`}>
                  <span
                    aria-hidden="true"
                    className={`flex size-7 shrink-0 items-center justify-center rounded-full text-sm ${
                      state === "done" ? "bg-ink text-page" : state === "now" ? "border-2 border-accent" : "bg-neutral-surface"
                    }`}
                  >
                    {state === "done" ? "✓" : state === "now" ? "●" : i + 1}
                  </span>
                  <span>
                    {label}
                    {state !== "later" ? <span className="font-normal text-ink-secondary"> · {state === "done" ? "done" : "working"}</span> : null}
                  </span>
                </li>
              );
            })}
          </ol>
        ) : null}
        <p role="status">
          Turning your idea into rules. This is try {run.tries} of 3. Usually under a minute. You can leave this page and
          it keeps going.
        </p>
        <SlowNotice since={run.created_at} />
      </section>
    );
  } else if (run.status === "needs_answer") {
    title = "A question first";
    body = <AnswersForm runId={run.id} questions={(run.questions ?? []).slice(0, 2)} sample={SAMPLES_ON} />;
  } else if (run.status === "failed") {
    title = "We couldn’t build this one";
    body = (
      <section className="grid gap-5">
        <p>Nothing was saved.</p>
        <div className="rounded-2xl bg-card p-5">
          <h2 className="text-xl font-semibold">What went wrong</h2>
          <p className="mt-2">{run.error ?? "The Strategist stopped before it finished."}</p>
        </div>
        <div className="grid gap-2">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-ink-secondary">Try</h2>
          <ul className="grid list-disc gap-1 ps-5">
            <li>Keep the 2 or 3 conditions that matter most</li>
            <li>Or describe it more simply</li>
          </ul>
        </div>
        <Link href="/new" className={`${PRIMARY_BTN} sm:max-w-xs`}>
          Edit my idea
        </Link>
      </section>
    );
  } else if (run.unsupported) {
    title = "Part of this we can’t do yet";
    // Section 5 also shows a closest version and a feature request. Neither has a backend row yet, so they are left out.
    body = (
      <section className="grid gap-5">
        <div className="rounded-2xl bg-card p-5">
          <h2 className="text-xl font-semibold">Can&rsquo;t do yet</h2>
          <p className="mt-2">{run.unsupported.missing}</p>
        </div>
        <Link href="/new" className={`${PRIMARY_BTN} sm:max-w-xs`}>
          Edit my idea
        </Link>
      </section>
    );
  } else if (version) {
    title = "Here are the rules";
    body = (
      <section className="grid gap-6">
        <p className="text-ink-secondary">Check they match what you meant. You can change any of them.</p>
        <div className="rounded-2xl bg-card p-5 min-[900px]:p-8">
          <Rules text={version.rules_text} />
        </div>
        <div className="grid gap-3">
          <RunTestButton versionId={version.id} strategyId={version.strategy_id} version={version.version} sample={SAMPLES_ON} label="Run backtest" />
          <p className="text-sm text-ink-secondary">
            Runs exactly these rules on past prices and compares them with SPY, holding back the last part of the dates.
          </p>
          <Link href={`/strategies/${version.strategy_id}`} className={`${SECONDARY_BTN} sm:max-w-xs`}>
            Edit rules
          </Link>
        </div>
      </section>
    );
  } else {
    title = "We couldn’t find the rules";
    body = (
      <section className="grid gap-4">
        <p>The run finished, but its rules did not load. Reload the page, or go to your strategies.</p>
        <Link href="/strategies" className={`${PRIMARY_BTN} sm:max-w-xs`}>
          Your strategies
        </Link>
      </section>
    );
  }

  return (
    <div className="mx-auto grid w-full max-w-[1160px] gap-6 px-5 py-6 min-[900px]:px-10">
      <div className="grid justify-items-start gap-3">
        {SAMPLES_ON ? <SampleLabel /> : null}
        <h1 className={H1}>{title}</h1>
      </div>
      <div className="grid max-w-xl gap-6">
        {run ? (
          <blockquote className="border-s-4 border-line ps-4 text-lg">
            {/* the idea is user text: plain text only */}
            {run.idea}
          </blockquote>
        ) : null}
        {body}
        <Disclaimer />
      </div>
    </div>
  );
}
