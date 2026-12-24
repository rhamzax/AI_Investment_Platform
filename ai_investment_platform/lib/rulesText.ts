// A period followed by a space ends a sentence. "0.5" and "BRK.B" have no space after the dot, so they stay whole.
// shortcut: an abbreviation such as "e.g. " would split; rules_text is written by code and has none.
export const sentences = (text: string) =>
  text.split(/\n+|(?<=[.!?])\s+/).map((s) => s.trim()).filter(Boolean);

const OPS: Record<string, string> = { "<": "below", ">": "above", crosses_above: "crosses above", crosses_below: "crosses below" };
const OPERAND = "([a-z]+\\(\\d+\\)|[a-z]+|-?\\d+(?:\\.\\d+)?)";
const COMPARE = new RegExp(`^${OPERAND} (<|>|crosses_above|crosses_below) ${OPERAND}$`);
const side = (s: string) => s.replace(/^(sma|ema|rsi)\(/, (m) => m.toUpperCase());
const upFirst = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

// The backtester stores a sell reason like "rsi(14) > 55 and stop_loss_pct 5". Shown in words; anything else stays as stored.
export function sellReason(stored: string): string {
  const parts = stored.split(" and ").map((p) => {
    const t = p.trim();
    const c = COMPARE.exec(t);
    if (c) return `${side(c[1])} ${OPS[c[2]]} ${side(c[3])}`;
    if (t === "next_open") return "sold at the next open";
    if (t === "same_close") return "sold at the close";
    const e = /^(stop_loss_pct|gain_target_pct|max_holding_days) (\d+(?:\.\d+)?)$/.exec(t);
    if (e) {
      if (e[1] === "stop_loss_pct") return `stop loss hit at ${e[2]}%`;
      if (e[1] === "gain_target_pct") return `take profit hit at ${e[2]}%`;
      return `held for the maximum of ${e[2]} day${e[2] === "1" ? "" : "s"}`;
    }
    return null;
  });
  return parts.includes(null) ? stored : upFirst(parts.join(" and "));
}
