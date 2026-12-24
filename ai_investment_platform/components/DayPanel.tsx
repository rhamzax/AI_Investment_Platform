import { Check, X } from "lucide-react";

import { Mark } from "@/components/BacktestChart";
import { day as fmtDay, pairText, signedUsd, usd2 } from "@/lib/format";
import type { Condition, Day, Details } from "@/lib/inspect";
import { indicatorName } from "@/lib/ruleSentences";

const nm = (x?: string | number) => indicatorName(String(x ?? ""));
const isPlain = (x?: string | number) => typeof x === "number" || (typeof x === "string" && x.trim() !== "" && Number.isFinite(Number(x)));

const OUTCOME: Record<string, string> = {
  ordered: "Order placed",
  no_room: "No free slot, so no order",
  ranked_out: "Ranked below the stocks that got the slots",
  waiting_no_bar: "Waiting: no price for this stock that day",
  zero_shares: "Cash was too low for one share",
  already_waiting: "An order was already waiting",
};
const LIMIT_NAME: Record<string, string> = { stop_loss_pct: "Stop loss", gain_target_pct: "Gain target", max_holding_days: "Maximum days held" };

// No wrapping, so the right-hand figures stay on the right at 390 px; the left text wraps instead.
const ROW = "flex justify-between gap-x-3 border-b border-line py-2.5";

function Result({ held }: { held: boolean }) {
  // The word and the icon carry the result, not colour.
  return (
    <span className={`inline-flex items-center gap-1 font-semibold ${held ? "text-good" : "text-ink-secondary"}`}>
      {held ? <Check size={16} strokeWidth={3} aria-hidden="true" /> : <X size={16} strokeWidth={3} aria-hidden="true" />}
      {held ? "True" : "False"}
    </span>
  );
}

function Rule({ c }: { c: Condition }) {
  let text: string;
  let numbers: string | null = null;
  if (c.rule) {
    const name = LIMIT_NAME[c.rule] ?? c.rule;
    if (c.rule === "max_holding_days") text = `${name}: ${c.limit} days`;
    else text = `${name}: ${c.limit}%`;
    numbers =
      c.rule === "max_holding_days"
        ? `Held ${c.days_held} ${c.days_held === 1 ? "day" : "days"} so far`
        : `Close ${usd2(c.close)} against ${c.rule === "stop_loss_pct" ? "stop" : "target"} ${usd2(c.level)}`;
  } else {
    const [l, r] = [nm(c.left), nm(c.right)];
    text = `${l} ${c.op} ${r}`;
    // A side that is a plain number in the rule (30) is not repeated as "30 was 30".
    const [showL, showR] = [!isPlain(c.left), !isPlain(c.right)];
    const [lv, rv] = pairText(c.left_value, c.right_value);
    const [pl, pr] = pairText(c.prev_left, c.prev_right);
    const now = [showL ? `${l} was ${lv}.` : "", showR ? `${r} was ${rv}.` : ""].filter(Boolean);
    const before = [showL && c.prev_left != null ? pl : "", showR && c.prev_right != null ? pr : ""].filter(Boolean);
    if (before.length) now.push(`The day before: ${before.join(" and ")}.`);
    numbers = now.join(" ") || null;
  }
  return (
    <li className="grid gap-0.5 border-b border-line py-2.5">
      <p className="flex flex-wrap items-center justify-between gap-x-3">
        {/* Rule text comes from the backtester: shown as plain text. */}
        <span className="font-medium">
          {c.ticker} · {text}
        </span>
        <Result held={c.held} />
      </p>
      {numbers ? <p className="text-sm text-ink-secondary tabular-nums">{numbers}</p> : null}
    </li>
  );
}

function RuleGroup({ title, rule, list }: { title: string; rule: "all" | "any"; list: Condition[] }) {
  if (list.length === 0) return null;
  return (
    <div className="grid gap-1">
      <h4 className="font-semibold">
        {title}: {rule === "all" ? "every rule must be true" : "one true rule is enough"}
      </h4>
      <ul>
        {list.map((c, i) => (
          <Rule key={i} c={c} />
        ))}
      </ul>
    </div>
  );
}

// One day from GET /backtests/{id}/days/{date}. Nothing here is worked out in the browser.
export function DayPanel({ d, costs }: { d: Day; costs?: Details["workings"]["slippage"] }) {
  const entry = d.conditions.filter((c) => c.group === "entry");
  const exit = d.conditions.filter((c) => c.group === "exit");
  return (
    <div className="grid gap-5">
      <div className="grid gap-1">
        <p className="text-sm text-ink-secondary">{d.period === "held_out" ? "Held-out dates" : "Built-on dates"}</p>
        {/* summary is written by the backtester from fixed templates */}
        <p>{d.summary}</p>
      </div>

      <dl className="grid grid-cols-2 gap-3">
        <div>
          <dt className="text-sm text-ink-secondary">Your strategy</dt>
          <dd className="text-lg font-semibold tabular-nums">{usd2(d.strategy_value)}</dd>
        </div>
        <div>
          <dt className="text-sm text-ink-secondary">SPY, same start</dt>
          <dd className="text-lg font-semibold tabular-nums">{usd2(d.spy_value)}</dd>
        </div>
      </dl>

      <section aria-labelledby="held" className="grid gap-1">
        <h3 id="held" className="text-sm text-ink-secondary">
          At the close
        </h3>
        <dl className="border-t border-line tabular-nums">
          {d.holdings.length === 0 ? (
            <div className={ROW}>
              <dt className="text-ink-secondary">Shares held</dt>
              <dd>None</dd>
            </div>
          ) : (
            d.holdings.map((h) => (
              <div key={h.ticker} className={ROW}>
                <dt>
                  {h.ticker}
                  <span className="block text-sm text-ink-secondary">
                    Bought {fmtDay(h.buy_date)} at {usd2(h.buy_price)} · {h.days_held} {h.days_held === 1 ? "day" : "days"} held
                  </span>
                </dt>
                <dd className="shrink-0 text-end">
                  {h.shares} × {usd2(h.close)}
                  <span className="block font-semibold">{usd2(h.value)}</span>
                </dd>
              </div>
            ))
          )}
          <div className={ROW}>
            <dt className="text-ink-secondary">Cash</dt>
            <dd className="font-semibold">{usd2(d.cash)}</dd>
          </div>
        </dl>
      </section>

      <section aria-labelledby="fills" className="grid gap-2">
        <h3 id="fills" className="font-semibold">
          Bought and sold
        </h3>
        {d.fills.length === 0 ? (
          <p className="text-ink-secondary">No trades filled on this day.</p>
        ) : (
          <ul className="grid gap-3">
            {d.fills.map((f, i) => (
              <li key={i} className="grid gap-0.5">
                <p className="flex items-center gap-2 font-medium">
                  <svg viewBox="-8 -8 16 16" className="h-4 w-4 shrink-0" aria-hidden="true">
                    <Mark kind={f.side} />
                  </svg>
                  {f.side === "buy" ? "Bought" : "Sold"} {f.shares} {f.ticker} at the {f.at}
                </p>
                <p className="text-sm tabular-nums">
                  Price before cost {usd2(f.raw_price)}, after cost {usd2(f.price)}
                  {f.slippage != null ? ` · cost ${usd2(f.slippage)} in total` : ""}
                  {f.cash_change != null ? ` · cash ${signedUsd(f.cash_change)}` : ""}
                </p>
                <p className="text-sm text-ink-secondary">
                  Decided {fmtDay(f.decided)}
                  {f.reason ? ` because ${indicatorName(f.reason)}` : ""}
                </p>
              </li>
            ))}
          </ul>
        )}
        {costs ? (
          <p className="text-sm text-ink-secondary">
            Costs in this test: {costs.buy_pct}% on a buy and {costs.sell_pct}% on a sell.
          </p>
        ) : null}
        {d.decisions.length > 0 ? (
          <ul className="grid gap-1 text-sm text-ink-secondary">
            {d.decisions.map((x, i) => (
              <li key={i}>
                {x.ticker}, {x.side === "buy" ? "buy" : "sell"} signal: {OUTCOME[x.outcome] ?? x.outcome}
                {x.rank != null ? ` (rank ${x.rank})` : ""}
                {x.fills_on ? `, fills ${fmtDay(x.fills_on)}` : ""}
              </li>
            ))}
          </ul>
        ) : null}
      </section>

      <section aria-labelledby="rules-day" className="grid gap-3">
        <h3 id="rules-day" className="font-semibold">
          The rules on this day
        </h3>
        {d.conditions.length === 0 ? <p className="text-ink-secondary">No rule was checked on this day.</p> : null}
        <RuleGroup title="Buy rules" rule={d.entry_rule} list={entry} />
        <RuleGroup title="Sell rules" rule={d.exit_rule} list={exit} />
      </section>
    </div>
  );
}
