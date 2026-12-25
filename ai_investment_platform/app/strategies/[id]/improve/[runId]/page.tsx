import { Check, TriangleAlert, X } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";

import { WorkingOnIt } from "@/components/BuildProgress";
import { Disclaimer } from "@/components/Disclaimer";
import { DecisionButtons, ScoreButton, StopButton } from "@/components/ImproveActions";
import { ImproveNotSetUp } from "@/components/ImproveSection";
import { Poller, SlowNotice } from "@/components/Poller";
import { Chip } from "@/components/StrategyBits";
import { day, NONE, signedPct, signedPoints, tone } from "@/lib/format";
import { heldOutReturn, reasonText, stopText, stretchScores, type ImproveRoundRow, type ImproveRunRow } from "@/lib/improve";
import { fetchImproveRounds, fetchImproveRun, fetchResult, fetchVersionById, read } from "@/lib/queries";
import { shownWarnings } from "@/lib/strategyRows";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

const WRAP = "mx-auto grid w-full max-w-5xl gap-8 px-5 py-6 text-sm min-[900px]:px-6 min-[900px]:py-12";
const H2 = "text-base font-semibold";

const pts = (v: number | null) => (v == null ? NONE : signedPoints(v));

// Four stretches of the dates the agent never saw, one row each: this version, the new one, SPY. Points = return minus biggest fall.
function Stretches({ round }: { round: ImproveRoundRow }) {
  const cols = [stretchScores(round.before), stretchScores(round.after), stretchScores(round.spy)];
  return (
    <table className="w-full border-collapse text-start">
      <caption className="sr-only">Score for each of four stretches of dates: this version, the new version and SPY</caption>
      <thead>
        <tr className="border-b border-line text-xs text-ink-secondary">
          <td />
          {["This version", "New", "SPY"].map((h) => (
            <th key={h} scope="col" className="py-2 ps-2 text-end font-semibold">
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody className="divide-y divide-line tabular-nums">
        {[0, 1, 2, 3].map((i) => (
          <tr key={i}>
            <th scope="row" className="min-h-11 py-2.5 pe-2 text-start font-normal text-ink-secondary">
              Stretch {i + 1}
            </th>
            {cols.map((c, j) => (
              <td key={j} className={`py-2.5 ps-2 text-end text-xs min-[600px]:text-sm ${j === 1 ? "font-semibold" : ""}`}>
                {pts(c[i])}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Round({ round, tried }: { round: ImproveRoundRow; tried: number | null }) {
  const kept = round.status === "kept";
  return (
    <li className="grid gap-3 rounded-2xl border border-line bg-card p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold">Round {round.n}</h3>
        <Chip strong={kept}>
          {kept ? <Check size={14} strokeWidth={3} aria-hidden="true" className="me-1" /> : <X size={14} strokeWidth={3} aria-hidden="true" className="me-1" />}
          {kept ? "Kept" : "Rejected"}
        </Chip>
      </div>
      <p className="text-base">{round.change_text ?? "No change was proposed."}</p>
      <p className="text-ink-secondary">{reasonText(round.reason_code, tried)}</p>
      {round.agent_reason ? (
        <p className="grid gap-0.5">
          <span className="text-xs font-semibold text-ink-secondary">The agent says</span>
          <span className="whitespace-pre-wrap break-words">{round.agent_reason}</span>
        </p>
      ) : null}
      <Stretches round={round} />
    </li>
  );
}

// Original, new version and SPY on the held-out dates: three blocks of the same size.
function Final({ run, newText }: { run: ImproveRunRow; newText: string }) {
  const blocks: [string, number | null][] = [
    ["Original", heldOutReturn(run.held_out, "original")],
    [newText, heldOutReturn(run.held_out, "winner")],
    ["SPY", heldOutReturn(run.held_out, "spy")],
  ];
  return (
    <div className="grid gap-3">
      <p className="text-sm text-ink-secondary">
        Last dates, kept out of every round · {day(run.c_start)} to {day(run.end_date)}
      </p>
      <div className="grid grid-cols-3 gap-2 min-[600px]:gap-4">
        {blocks.map(([name, v]) => (
          <div key={name} className="grid min-w-0 gap-1">
            <p className="text-sm text-ink-secondary">{name}</p>
            <p className={`text-2xl font-semibold tracking-tight tabular-nums max-[420px]:text-lg ${v == null ? "text-ink-secondary" : tone(v)}`}>
              {v == null ? NONE : signedPct(v)}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}

export default async function ImproveRunPage({ params }: { params: Promise<{ id: string; runId: string }> }) {
  const { id, runId } = await params;
  const loaded = await read(async () => {
    const db = await createClient();
    const run = await fetchImproveRun(db, id, runId);
    if (!run) return null;
    const [rounds, base, made] = await Promise.all([
      fetchImproveRounds(db, run.id),
      fetchVersionById(db, run.base_version_id),
      run.new_version_id ? fetchVersionById(db, run.new_version_id) : null,
    ]);
    const result = base ? await fetchResult(db, id, base.version) : null;
    return { run, rounds, base, made, result };
  });
  if (!loaded.ready) {
    return (
      <div className={WRAP}>
        <ImproveNotSetUp />
      </div>
    );
  }
  if (!loaded.data) notFound();
  const { run, rounds, base, made, result } = loaded.data;
  const running = run.status === "running";
  const tried = run.tried_total;
  const warnings = result?.backtest ? shownWarnings(result.backtest) : [];
  const winner = run.best_round != null;
  const uses = run.held_out_uses ?? 0;
  const beatOriginal = (heldOutReturn(run.held_out, "winner") ?? -Infinity) > (heldOutReturn(run.held_out, "original") ?? Infinity);
  const awaitingScore = !!run.keep_id && run.status === "done" && winner && !run.held_out;

  return (
    <div className={WRAP}>
      <div className="grid justify-items-start gap-3">
        <Link href={base && result ? `/strategies/${id}/v/${base.version}` : `/strategies/${id}`} className="inline-flex min-h-11 items-center underline underline-offset-4">
          Back to {result?.strategy.name ?? "the strategy"}
        </Link>
        <h1 className="text-2xl font-semibold tracking-tight">{run.keep_id ? "Keep improving" : "Improving"}{result ? `: ${result.strategy.name}` : ""}</h1>
        <p className="flex flex-wrap items-center gap-2">
          {base ? <Chip>Based on version {base.version}</Chip> : null}
          <Chip>{running ? "Running" : run.status === "done" ? "Finished" : run.status === "stopped" ? "Stopped" : "Failed"}</Chip>
        </p>
        <Disclaimer />
      </div>

      <section aria-label="Where it stands" className="grid gap-3">
        {running ? (
          <>
            <Poller active />
            <WorkingOnIt>
              Round {Math.min(rounds.length + 1, run.max_rounds)} of {run.max_rounds}: the agent is proposing one change, then testing it.
            </WorkingOnIt>
            <SlowNotice since={run.created_at} />
            {/* Sticks to the bottom of the screen on a phone, so Stop never scrolls away. */}
            <div className="sticky bottom-0 z-10 -mx-5 border-t border-line bg-page px-5 py-3 min-[900px]:static min-[900px]:mx-0 min-[900px]:border-0 min-[900px]:p-0">
              <StopButton runId={run.id} keepId={run.keep_id} />
            </div>
          </>
        ) : null}
        <p className="max-w-xl">
          <span className="font-semibold">Versions tried on this strategy: {tried ?? rounds.length}.</span>{" "}
          <span className="text-ink-secondary">The more you try, the more likely one looks good by luck.</span>
        </p>
        <p className="max-w-xl text-ink-secondary">
          Each score is a stretch’s return minus its biggest fall, in points. The four stretches are separate parts of the dates the agent was never shown.
          AI use so far: {run.cost_cents.toFixed(1)} of 50 cents.
        </p>
      </section>

      {rounds.length > 0 ? (
        <section aria-labelledby="rounds" className="grid gap-3">
          <h2 id="rounds" className={H2}>
            Rounds
          </h2>
          <ol className="grid gap-3">
            {rounds.map((r) => (
              <Round key={r.id} round={r} tried={tried} />
            ))}
          </ol>
        </section>
      ) : running ? null : (
        <p className="text-ink-secondary">No rounds were finished.</p>
      )}

      {!running ? (
        <section aria-labelledby="end" className="grid gap-4">
          {run.status === "failed" ? (
            <>
              <h2 id="end" className={H2}>The run failed</h2>
              <p className="rounded-2xl border border-line bg-card p-5">{run.error ?? "Something went wrong. Rounds that finished are shown above."}</p>
            </>
          ) : !winner ? (
            <>
              <h2 id="end" className={H2}>No improvement found after {rounds.length} {rounds.length === 1 ? "try" : "tries"}</h2>
              <p className="max-w-xl text-ink-secondary">
                That is a normal result, not an error. Your version stays as it is. {stopText(run.stop_reason, run.max_rounds)}
              </p>
            </>
          ) : (
            <>
              <h2 id="end" className={H2}>{run.held_out ? (beatOriginal ? "It beat your original on the last dates" : "It did not beat your original on the last dates") : awaitingScore ? "A candidate, not yet scored on the last dates" : "Stopped before the last dates were scored"}</h2>
              <p className="max-w-xl text-ink-secondary">
                {stopText(run.stop_reason, run.max_rounds)} Doing better on past dates does not mean it will do better from here.
              </p>
              {run.held_out ? (
                <>
                  <Final run={run} newText={made ? `New, version ${made.version}` : "New version"} />
                  {uses > 1 ? (
                    <p className="max-w-xl rounded-2xl bg-warning p-4 text-warning-ink">
                      These last dates have now been used {uses} times. Not new evidence.
                    </p>
                  ) : null}
                  {run.decision === "accepted" ? (
                    <p>
                      Saved{made ? <> as <Link href={`/strategies/${id}/v/${made.version}`} className="underline underline-offset-4">version {made.version}</Link></> : " as a new version"}. Your original is unchanged.
                    </p>
                  ) : run.decision === "rejected" ? (
                    <p>Discarded. Your original is unchanged.</p>
                  ) : run.keep_id ? (
                    <p className="text-ink-secondary">Keep improving only saves suggestions. Run once to save a version.</p>
                  ) : run.status === "done" ? (
                    <DecisionButtons runId={run.id} />
                  ) : null}
                </>
              ) : awaitingScore ? (
                <ScoreButton runId={run.id} />
              ) : (
                <p>Nothing was saved. You can run it again.</p>
              )}
            </>
          )}
        </section>
      ) : null}

      <section aria-labelledby="warn" className="grid gap-3 rounded-2xl bg-warning p-5 text-warning-ink">
        <h2 id="warn" className="flex items-center gap-2 text-base font-semibold">
          <TriangleAlert size={24} strokeWidth={2.5} aria-hidden="true" className="shrink-0" />
          Warnings
        </h2>
        {warnings.length > 0 ? (
          <ul className="grid list-disc gap-2 ps-5">
            {warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        ) : (
          <p>The test of the original version returned no warnings.</p>
        )}
        <p>Simulated results, not investment advice. Past dates say nothing certain about the future.</p>
      </section>
    </div>
  );
}
