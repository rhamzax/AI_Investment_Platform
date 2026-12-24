const CAN = [
  ["Price", "open, close, high, low and volume"],
  ["Averages", "for example the 200-day average"],
  ["RSI", "how hard a stock has risen or fallen lately"],
  ["Exits", "a stop loss, or a set number of days"],
];
const CANNOT = ["News, tweets or earnings", "Options, shorting or borrowing", "Trades within the day", "Weekly or monthly schedules"];

// Beside the idea box: what an idea can be made of. Matches the lists in backend/strategy/spec.py.
export function NextSteps() {
  return (
    <aside className="grid content-start gap-5 rounded-2xl border border-line bg-card p-5">
      <section aria-labelledby="can" className="grid gap-3">
        <h2 id="can" className="font-semibold">What you can use</h2>
        <dl className="grid gap-3">
          {CAN.map(([name, text]) => (
            <div key={name}>
              <dt>{name}</dt>
              <dd className="text-xs text-ink-secondary">{text}</dd>
            </div>
          ))}
        </dl>
      </section>
      <section aria-labelledby="cannot" className="grid gap-2 border-t border-line pt-5">
        <h2 id="cannot" className="font-semibold">Not yet</h2>
        <ul className="grid gap-1 text-xs text-ink-secondary">
          {CANNOT.map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ul>
      </section>
    </aside>
  );
}
