import { day, orNone, plainNumber, signedPercent, usd2 } from "@/lib/format";
import type { Details, Working } from "@/lib/inspect";

const MINUS = "−";
const pct = (p: number) => `${p < 0 ? MINUS : ""}${Math.abs(p)}%`;

type Period = { label: string; w: Working };

// The formula in words, with this test's numbers as the route sent them.
function Return({ w, buy }: { w: Working; buy: Details["workings"]["spy_buy"] }) {
  return (
    <>
      <p>
        Your strategy: {usd2(w.end_value)} at the close on {day(w.end_date)}, divided by {usd2(w.start_value)} at the start, minus 1, is{" "}
        <strong>{signedPercent(w.return_pct)}</strong>.
      </p>
      <p>
        SPY, same dates: {usd2(w.spy.end_value)} divided by {usd2(w.spy.start_value)}, minus 1, is <strong>{signedPercent(w.spy.return_pct)}</strong>.
      </p>
      {buy ? (
        <p className="text-ink-secondary">
          SPY is worked out as if you spent the same money on {plainNumber(buy.shares)} shares on {day(buy.date)} at {usd2(buy.price)} each, after cost,
          and kept {usd2(buy.cash_left)} in cash.
        </p>
      ) : null}
      {w.vs_spy_points != null ? (
        <p>
          Against SPY: your return minus SPY&rsquo;s return is <strong>{w.vs_spy_points > 0 ? "+" : w.vs_spy_points < 0 ? MINUS : ""}{Math.abs(w.vs_spy_points)} points</strong>.
        </p>
      ) : null}
    </>
  );
}

function Fall({ w }: { w: Working }) {
  const d = w.drawdown;
  if (!d.fall) return <p>The value never closed below an earlier high, so there was no fall.</p>;
  return (
    <p>
      The highest close before the low was {usd2(d.peak)} {d.peak_date ? `on ${day(d.peak_date)}` : "at the start"}. The lowest close after it was{" "}
      {usd2(d.trough)} on {day(d.trough_date)}. The low divided by the high, minus 1, is <strong>{signedPercent(-d.pct)}</strong>.
    </p>
  );
}

function Win({ w }: { w: Working }) {
  if (!w.trades) return <p>No trade was closed on these dates, so there is no win rate.</p>;
  return (
    <p>
      {w.wins} of {w.trades} closed trades sold for more than they cost. {w.wins} divided by {w.trades} is <strong>{orNone(w.win_rate_pct, pct)}</strong>. A trade
      still open at the end is not counted.
    </p>
  );
}

function Sharpe({ w }: { w: Working }) {
  const s = w.sharpe;
  if (s.value == null) return <p>Sharpe needs at least 2 daily changes in value that are not all the same. These dates had {s.returns}.</p>;
  return (
    <p>
      From {s.returns} daily changes in value: the average change was {plainNumber(s.mean_daily)} and the spread (standard deviation) was {plainNumber(s.sd_daily)}.
      Average divided by spread, times the square root of 252 trading days, is <strong>{s.value.toFixed(2)}</strong>. No risk-free rate is taken off.
    </p>
  );
}

// Four numbers, each with its working for both sets of dates. Native disclosure: works with a keyboard and no script.
export function Workings({ details }: { details: Details }) {
  const { in_sample, held_out, spy_buy } = details.workings;
  const periods: Period[] = [{ label: `Built on · ${day(in_sample.start_date)} to ${day(in_sample.end_date)}`, w: in_sample }];
  if (held_out) periods.push({ label: `Held out · ${day(held_out.start_date)} to ${day(held_out.end_date)}`, w: held_out });
  const items: [string, (p: Period) => React.ReactNode][] = [
    ["return", (p) => <Return w={p.w} buy={p.label.startsWith("Built") ? spy_buy : undefined} />],
    ["biggest fall", (p) => <Fall w={p.w} />],
    ["win rate", (p) => <Win w={p.w} />],
    ["Sharpe ratio", (p) => <Sharpe w={p.w} />],
  ];
  return (
    <section aria-labelledby="working" className="grid max-w-2xl gap-3">
      <h2 id="working" className="text-base font-semibold">
        How the numbers are worked out
      </h2>
      <div className="divide-y divide-line border-y border-line">
        {items.map(([name, body]) => (
          <details key={name} className="group">
            <summary className="flex min-h-11 cursor-pointer items-center justify-between gap-3 py-2 font-medium">
              How is the {name} worked out?
              <span aria-hidden="true" className="text-ink-secondary transition-transform group-open:rotate-90">
                ›
              </span>
            </summary>
            <div className="grid gap-4 pb-4">
              {periods.map((p) => (
                <div key={p.label} className="grid gap-2 tabular-nums">
                  <h3 className="text-sm text-ink-secondary">{p.label}</h3>
                  {body(p)}
                </div>
              ))}
            </div>
          </details>
        ))}
      </div>
    </section>
  );
}
