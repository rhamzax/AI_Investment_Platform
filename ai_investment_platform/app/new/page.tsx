import Link from "next/link";
import { notFound } from "next/navigation";

import { AnswersForm } from "@/components/AnswersForm";
import { APP_PRIMARY, APP_SECONDARY } from "@/components/AuthCard";
import { StepList, stepNumber, WorkingOnIt } from "@/components/BuildProgress";
import { Disclaimer } from "@/components/Disclaimer";
import { IdeaForm, RetryIdea } from "@/components/IdeaForm";
import { MethodPicker } from "@/components/MethodPicker";
import { NextSteps } from "@/components/NextSteps";
import { NotSetUp } from "@/components/NotSetUp";
import { Poller, SlowNotice } from "@/components/Poller";
import { Rules } from "@/components/Rules";
import { RunTestButton } from "@/components/RunTestButton";
import { fetchAgentRun, fetchStrategyDetail, fetchUsage, fetchVersionById, read } from "@/lib/queries";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

const BUSY = "The AI service is busy right now. Your idea was not used up, try again in a few minutes.";
const CANT = "We can't test that yet: ";
const H1 ="text-2xl font-semibold tracking-tight";

export default async function NewPage({
  searchParams,
}: {
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  const { run: runId, edit: editId, from: fromId } = await searchParams;
  const supabase = await createClient();

  // The run id is in the address, so a reload comes back to the same state.
  // `edit` is also a run id: the form opens with that run's idea filled in, so no user text is in the address.
  const loaded = await read(async () => {
    if (typeof runId !== "string") await fetchUsage(supabase); // only to find out whether the tables exist
    const editRun = typeof editId === "string" && typeof runId !== "string" ? await fetchAgentRun(supabase, editId) : null;
    const run = typeof runId === "string" ? await fetchAgentRun(supabase, runId) : null;
    const version =
      run?.status === "done" && run.strategy_version_id ? await fetchVersionById(supabase, run.strategy_version_id) : null;
    // `from` is a strategy id: the box opens with its rules, written by code, so no user text is in the address.
    const from = typeof fromId === "string" && !editRun && !run ? await fetchStrategyDetail(supabase, fromId) : null;
    const rules = from?.versions[0]?.version.rules_text;
    // shortcut: cut at 900 characters (the idea limit is 1000), which can end mid-sentence on a very long rule set.
    return { run, version, draft: editRun?.idea ?? (rules ? `Change these rules: ${rules.slice(0, 900)}\n\nChange: ` : "") };
  });
  if (loaded.ready && typeof runId === "string" && !loaded.data.run) notFound();
  const run = loaded.ready ? loaded.data.run : null;
  const version = loaded.ready ? loaded.data.version : null;

  const editHref = run ? `/new?edit=${encodeURIComponent(run.id)}` : "/new";
  let body: React.ReactNode;
  let title = "New test";
  let aside: React.ReactNode = null;
  let wide = false;

  if (!loaded.ready) {
    body = (
      <>
        <NotSetUp />
        <IdeaForm off />
      </>
    );
    aside = <NextSteps />;
  } else if (!run) {
    body = <MethodPicker initialIdea={loaded.data.draft} />;
    aside = <NextSteps />;
  } else if (run.status === "running") {
    title = "The Strategist is working";
    // Only the row's own step is shown. A run that has not said which step it is on shows no step as done.
    const step = stepNumber(run.step);
    body = (
      <section className="grid gap-5">
        <Poller active />
        {step ? <StepList step={step} /> : <WorkingOnIt>Turning your idea into rules.</WorkingOnIt>}
        {run.tries > 1 ? <p className="text-ink-secondary">This is try {run.tries} of 3.</p> : null}
        <p className="text-ink-secondary">You can leave this page and it keeps going.</p>
        <SlowNotice since={run.created_at} />
      </section>
    );
  } else if (run.status === "needs_answer") {
    title = "A question first";
    body = <AnswersForm runId={run.id} questions={(run.questions ?? []).slice(0, 2)} options={run.options ?? []} />;
  } else if (run.status === "failed" && run.error === BUSY) {
    title = "The AI is busy";
    body = (
      <section className="grid gap-5">
        <p>{BUSY}</p>
        <RetryIdea idea={run.idea} />
        <Link href={editHref} className={`${APP_SECONDARY}`}>
          Edit my idea
        </Link>
      </section>
    );
  } else if (run.status === "failed" && run.error?.startsWith(CANT)) {
    const reason = run.error.slice(CANT.length);
    title = "We can’t test that yet";
    aside = <NextSteps open />;
    body = (
      <section className="grid gap-5">
        <div className="rounded-2xl border border-line bg-card p-5">
          <h2 className="text-base font-semibold">Can&rsquo;t do yet</h2>
          <p className="mt-2">{reason.charAt(0).toUpperCase() + reason.slice(1)}</p>
        </div>
        <Link href={editHref} className={`${APP_PRIMARY}`}>
          Edit my idea
        </Link>
      </section>
    );
  } else if (run.status === "failed") {
    title = "We couldn’t build this one";
    const unclear = run.error?.includes("describing it more simply");
    body = (
      <section className="grid gap-5">
        <p>Nothing was saved.</p>
        <div className="rounded-2xl border border-line bg-card p-5">
          <h2 className="text-base font-semibold">What went wrong</h2>
          <p className="mt-2">
            {unclear
              ? "We couldn’t turn that into rules we can test. Try again, or say exactly when to buy and when to sell."
              : (run.error ?? "The Strategist stopped before it finished.")}
          </p>
        </div>
        <div className="grid gap-2">
          <h2 className="text-sm font-semibold">Try</h2>
          <ul className="grid list-disc gap-1 ps-5">
            <li>Say when to buy, with a number</li>
            <li>Say when to sell: a gain, a loss or a number of days</li>
            <li>Name the stock</li>
          </ul>
        </div>
        <Link href={editHref} className={`${APP_PRIMARY}`}>
          Edit my idea
        </Link>
      </section>
    );
  } else if (run.unsupported) {
    title = "Part of this we can’t do yet";
    body = (
      <section className="grid gap-5">
        <div className="rounded-2xl border border-line bg-card p-5">
          <h2 className="text-base font-semibold">Can&rsquo;t do yet</h2>
          <p className="mt-2">{run.unsupported.missing}</p>
        </div>
        {run.unsupported.closest_rules ? (
          <div className="grid gap-2">
            <h2 className="text-sm font-semibold">Closest version we can build</h2>
            <div className="rounded-2xl border border-line bg-card p-5">
              <Rules text={run.unsupported.closest_rules} />
            </div>
          </div>
        ) : null}
        <Link href={editHref} className={`${APP_PRIMARY}`}>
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
          <div className="rounded-2xl border border-line bg-card p-5">
            <Rules text={version.rules_text} reveal wide />
          </div>
        </div>
        <div className="grid gap-3">
          <RunTestButton versionId={version.id} strategyId={version.strategy_id} version={version.version} label="Run backtest" />
          <p className="text-sm text-ink-secondary">
            Runs exactly these rules on past prices and compares them with SPY, holding back the last part of the dates.
          </p>
          <Link href={`/strategies/${version.strategy_id}/edit`} className={`${APP_SECONDARY}`}>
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
        <Link href="/strategies" className={`${APP_PRIMARY}`}>
          Your strategies
        </Link>
      </section>
    );
  }

  return (
    <div className="mx-auto grid w-full max-w-5xl gap-6 px-5 py-6 text-sm min-[900px]:px-6 min-[900px]:py-12">
      <div>
        <h1 className={H1}>{title}</h1>
        {aside && !run ? (
          <p className="mt-1 text-ink-secondary">
            Describe it in plain English. You check the exact rules before anything runs.
          </p>
        ) : null}
      </div>
      <div className={`grid items-start gap-8 ${aside ? "min-[1100px]:grid-cols-[minmax(0,1fr)_18rem]" : ""}`}>
        <div className={`grid gap-6 ${wide || aside ? "" : "max-w-xl"}`}>
          {run ? (
            <blockquote className="border-s-2 border-line ps-4 text-base">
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
