"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { PRIMARY_BTN } from "@/components/AuthCard";
import { FIELD } from "@/components/IdeaForm";
import { detailText, NETWORK_ERROR, postJson } from "@/lib/m1Api";

const CHOOSE = "You choose for me";
const OPTION =
  "flex min-h-14 cursor-pointer items-center gap-3 rounded-2xl bg-card px-4 py-3 has-[:checked]:outline-2 has-[:checked]:outline-accent has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-accent";

// One question at a time. Questions and choices come from the model: shown as plain text only.
// A question with a list of choices gets radio buttons; one without gets a text box.
export function AnswersForm({
  runId,
  questions,
  options,
  sample,
}: {
  runId: string;
  questions: string[];
  options: string[][];
  sample: boolean;
}) {
  const router = useRouter();
  const [index, setIndex] = useState(0);
  const [answers, setAnswers] = useState(() => questions.map(() => CHOOSE));
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);

  const choices = options[index] ?? [];
  const last = index >= questions.length - 1;

  async function send(final: string[]) {
    setError("");
    setSending(true);
    if (sample) {
      router.push("/new?run=sample-rules");
      return;
    }
    try {
      const { status, data } = await postJson(`/strategist/runs/${encodeURIComponent(runId)}/answers`, { answers: final });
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

  const set = (value: string) => setAnswers(answers.map((a, j) => (j === index ? value : a)));
  const clean = answers.map((a) => a.trim() || CHOOSE);

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        if (sending) return;
        if (last) send(clean);
        else setIndex(index + 1);
      }}
      className="grid gap-5"
    >
      <p className="text-sm text-ink-secondary">Question {index + 1} of up to 2</p>
      {choices.length > 0 ? (
        <fieldset key={index} className="grid gap-3">
          <legend className="mb-3 text-2xl font-semibold">{questions[index]}</legend>
          {[...choices, CHOOSE].map((c) => (
            <label key={c} className={OPTION}>
              <input
                type="radio"
                name={`q${index}`}
                value={c}
                checked={answers[index] === c}
                onChange={() => set(c)}
                className="size-5 accent-accent"
              />
              {c}
            </label>
          ))}
        </fieldset>
      ) : (
        <div key={index} className="grid gap-2">
          <label htmlFor="answer" className="text-2xl font-semibold">
            {questions[index]}
          </label>
          <input
            id="answer"
            type="text"
            maxLength={300}
            value={answers[index] === CHOOSE ? "" : answers[index]}
            onChange={(e) => set(e.target.value)}
            aria-describedby="answer-help"
            className={`${FIELD} min-h-12`}
          />
          <p id="answer-help" className="text-sm text-ink-secondary">
            Leave it blank and we choose for you.
          </p>
        </div>
      )}
      <p role="alert" className="font-semibold text-critical empty:hidden">
        {error}
      </p>
      <button type="submit" disabled={sending} className={`${PRIMARY_BTN} sm:max-w-xs`}>
        {sending ? "Sending…" : last ? "Continue" : "Next question"}
      </button>
      <button
        type="button"
        disabled={sending}
        onClick={() => send(questions.map(() => CHOOSE))}
        className="min-h-11 justify-self-start px-2 font-semibold underline underline-offset-4 disabled:opacity-50"
      >
        Skip questions
      </button>
    </form>
  );
}
