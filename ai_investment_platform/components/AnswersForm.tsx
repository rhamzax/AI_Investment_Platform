"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { PRIMARY_BTN } from "@/components/AuthCard";
import { FIELD } from "@/components/IdeaForm";
import { detailText, NETWORK_ERROR, postJson } from "@/lib/m1Api";

// Questions come from the model: shown as plain text only.
export function AnswersForm({ runId, questions, sample }: { runId: string; questions: string[]; sample: boolean }) {
  const router = useRouter();
  const [answers, setAnswers] = useState(() => questions.map(() => ""));
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);

  // `skip` sends "You choose for me" for every question.
  async function send(skip: boolean) {
    setError("");
    setSending(true);
    if (sample) {
      router.push("/new?run=sample-rules");
      return;
    }
    try {
      const { status, data } = await postJson(`/strategist/runs/${encodeURIComponent(runId)}/answers`, {
        answers: answers.map((a) => (skip ? "" : a.trim()) || "You choose for me"),
      });
      if (status === 202) {
        router.refresh();
        return;
      }
      setError(detailText(data, "We couldn't send your answers. Try again."));
    } catch {
      setError(NETWORK_ERROR);
    }
    setSending(false);
  }

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        send(false);
      }}
      className="grid gap-5"
    >
      {questions.map((q, i) => (
        <div key={i} className="grid gap-2">
          <label htmlFor={`q${i}`} className="text-xl font-semibold">
            <span className="block text-sm font-normal text-ink-secondary">
              Question {i + 1} of up to 2
            </span>
            {q}
          </label>
          <input
            id={`q${i}`}
            type="text"
            maxLength={300}
            value={answers[i]}
            onChange={(e) => setAnswers(answers.map((a, j) => (j === i ? e.target.value : a)))}
            className={`${FIELD} min-h-12`}
          />
        </div>
      ))}
      <p className="text-sm text-ink-secondary">Leave an answer blank to let the Strategist choose.</p>
      <p role="alert" className="font-semibold text-critical empty:hidden">
        {error}
      </p>
      <button type="submit" disabled={sending} className={`${PRIMARY_BTN} sm:max-w-xs`}>
        {sending ? "Sending…" : "Continue"}
      </button>
      <button
        type="button"
        disabled={sending}
        onClick={() => send(true)}
        className="min-h-11 justify-self-start px-2 font-semibold underline underline-offset-4 disabled:opacity-50 sm:justify-self-auto sm:max-w-xs"
      >
        Skip questions
      </button>
    </form>
  );
}
