import Link from "next/link";
import { notFound } from "next/navigation";

import { AnswersForm } from "@/components/AnswersForm";
import { PRIMARY_BTN, SECONDARY_BTN } from "@/components/AuthCard";
import { StepList, stepNumber, WorkingOnIt } from "@/components/BuildProgress";
import { Disclaimer } from "@/components/Disclaimer";
import { IdeaForm } from "@/components/IdeaForm";
import { NextSteps } from "@/components/NextSteps";
import { NotSetUp } from "@/components/NotSetUp";
import { Poller, SlowNotice } from "@/components/Poller";
import { Rules } from "@/components/Rules";
import { RunTestButton } from "@/components/RunTestButton";
import { fetchAgentRun, fetchVersionById, read } from "@/lib/queries";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

const H1 = "text-4xl font-semibold leading-tight tracking-tight min-[900px]:text-6xl";

export default async function NewPage({
  searchParams,
}: {
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  const { run: runId } = await searchParams;
  const supabase = await createClient();

  // The run id is in the address, so a reload comes back to the same state.
  const loaded = await read(async () => {
    const run = typeof runId === "string" ? await fetchAgentRun(supabase, runId) : null;
    const version =
      run?.status === "done" && run.strategy_version_id ? await fetchVersionById(supabase, run.strategy_version_id) : null;
    return { run, version };
  });
  if (loaded.ready && typeof runId === "string" && !loaded.data.run) notFound();
  const run = loaded.ready ? loaded.data.run : null;
  const version = loaded.ready ? loaded.data.version : null;

  let body: React.ReactNode;
  let title = "What do you want to test?";
  let aside: React.ReactNode = null;
  let wide = false;

  if (!loaded.ready) {
    body = <NotSetUp />;
  } else if (!run) {
    body = <IdeaForm />;
    aside = <NextSteps />;
  } else if (run.status === "running") {
    title = "The Strategist is working";
    // Only the row's own step is shown. A run that has not said which step it is on shows no step as done.
    const step = stepNumber(run.step);
    body = (
      <section className="grid gap-5">
        <Poller active />
        {step ? <StepList step={step} /> : <WorkingOnIt>Turning your idea into rules.</WorkingOnIt>}
        <p className="text-ink-secondary">
          This is try {run.tries} of 3. You can leave this page and it keeps going.
        </p>
        <SlowNotice since={run.created_at} />
      </section>
    );
  } else if (run.status === "needs_answer") {
    title = "A question first";
    body = <AnswersForm runId={run.id} questions={(run.questions ?? []).slice(0, 2)} options={run.options ?? []} />;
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
    body = (
      <section className="grid gap-5">
        <div className="rounded-2xl bg-card p-5">
          <h2 className="text-xl font-semibold">Can&rsquo;t do yet</h2>
          <p className="mt-2">{run.unsupported.missing}</p>
        </div>
        {run.unsupported.closest_rules ? (
          <div className="grid gap-2">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-ink-secondary">Closest version we can build</h2>
            <div className="rounded-2xl bg-card p-5">
              <Rules text={run.unsupported.closest_rules} />
            </div>
          </div>
        ) : null}
        <Link href="/new" className={`${PRIMARY_BTN} sm:max-w-xs`}>
          Edit my idea
        </Link>
      </section>
    );
  } else if (version) {
    title = "Here are the rules";
    wide = true;
    body = (
      <section className="grid items-start gap-6 min-[1100px]:grid-cols-[minmax(0,1fr)_minmax(0,22rem)] min-[1100px]:gap-12">
        <div className="grid gap-4">
          <p className="text-ink-secondary">Check they match what you meant. You can change any of them.</p>
          <div className="rounded-2xl bg-card p-5 min-[900px]:p-8">
            <Rules text={version.rules_text} reveal wide />
          </div>
        </div>
        <div className="grid gap-3">
          <RunTestButton versionId={version.id} strategyId={version.strategy_id} version={version.version} label="Run backtest" />
          <p className="text-sm text-ink-secondary">
            Runs exactly these rules on past prices and compares them with SPY, holding back the last part of the dates.
          </p>
          <Link href={`/strategies/${version.strategy_id}/edit`} className={`${SECONDARY_BTN} sm:max-w-xs`}>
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
    <div className="mx-auto grid w-full max-w-[2200px] gap-6 px-5 py-6 min-[900px]:px-10">
      <h1 className={H1}>{title}</h1>
      <div className={`grid items-start gap-8 ${aside ? "min-[1200px]:grid-cols-2 min-[1200px]:gap-16" : ""}`}>
        <div className={`grid gap-6 ${wide ? "" : "max-w-xl"}`}>
          {run ? (
            <blockquote className="border-s-4 border-line ps-4 text-lg">
              {/* the idea is user text: plain text only */}
              {run.idea}
            </blockquote>
          ) : null}
          {body}
          <Disclaimer />
        </div>
        {aside}
      </div>
    </div>
  );
}
