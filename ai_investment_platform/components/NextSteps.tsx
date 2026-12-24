const STEPS = [
  ["We write the rules", "Your idea becomes exact buy and sell rules, in plain English. You check them."],
  ["We test them", "The rules run on past prices, with the last part of the dates held back."],
  ["You see how they did", "The result sits next to SPY, with the warnings. Nothing is hidden."],
];

// What happens after the idea is sent. Shown beside the idea box while there is nothing else to show.
export function NextSteps() {
  return (
    <section aria-labelledby="next" className="grid content-start gap-5 rounded-2xl bg-card p-6 min-[900px]:p-8">
      <h2 id="next" className="text-2xl font-semibold tracking-tight">
        What happens next
      </h2>
      <ol className="grid gap-5">
        {STEPS.map(([name, text], i) => (
          <li key={name} className="grid grid-cols-[auto_minmax(0,1fr)] items-start gap-4">
            <span aria-hidden="true" className="flex size-8 items-center justify-center rounded-full bg-neutral-surface font-semibold">
              {i + 1}
            </span>
            <span className="grid gap-1">
              <span className="text-lg font-semibold">{name}</span>
              <span className="text-ink-secondary">{text}</span>
            </span>
          </li>
        ))}
      </ol>
    </section>
  );
}
