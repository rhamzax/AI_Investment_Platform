// A StrategySpec as plain sentences with its changeable numbers marked as inputs. Wording follows
// backend/strategy/describe.py. Anything this file does not know falls back to the matching sentence of rules_text.
// No imports, so a plain node script can run it.

export type Input = {
  path: string[];
  raw: number; // what the spec holds
  shown: number; // what the box shows (a percent, where the spec holds a multiplier)
  toRaw: (shown: number) => number;
  lo: number;
  loOpen?: boolean;
  hi: number;
  hiOpen?: boolean;
  int: boolean;
  prefix?: string;
  unit?: string | [string, string]; // [one, many]
};
export type Part = string | Input;
export type Row = Part[];
export type Card = { id: string; title: string; joiner?: string; rows: Row[] };

// The backtester names indicators "rsi(14)"; the page says "RSI(14)".
export const indicatorName = (s: string) => s.replace(/\b(rsi|sma|ema|atr)\(/gi, (m) => m.toUpperCase());

export const isInput = (p: Part): p is Input => typeof p !== "string";
export const inputKey = (i: Input) => i.path.join("/");
export const unitOf = (i: Input, n: number) => (Array.isArray(i.unit) ? (n === 1 ? i.unit[0] : i.unit[1]) : (i.unit ?? ""));
const glue = (u: string) => (u === "" || /^[%-]/.test(u) ? "" : " ");
export const inputText = (i: Input, v: string | number) => {
  const u = unitOf(i, Number(v));
  return `${i.prefix ?? ""}${v}${glue(u)}${u}`;
};
export const rowText = (row: Row, show: (i: Input) => string = (i) => inputText(i, i.shown)) =>
  row.map((p) => (isInput(p) ? show(p) : p)).join("");

export function rangeHint(i: Input): string {
  const lo = i.loOpen ? `above ${i.lo}` : `from ${i.lo}`;
  const hi = i.hiOpen ? `below ${i.hi}` : `up to ${i.hi}`;
  const both = !i.loOpen && !i.hiOpen ? `from ${i.lo} to ${i.hi}` : `${lo}, ${hi}`;
  return `Use a ${i.int ? "whole " : ""}number ${both}.`;
}
export const problemWith = (i: Input, n: number): string =>
  !Number.isFinite(n) ? "Enter a number." : (i.int && !Number.isInteger(n)) || n < i.lo || n > i.hi || (i.loOpen && n === i.lo) || (i.hiOpen && n === i.hi) ? rangeHint(i) : "";

const bad = () => new Error("unknown part");
type Obj = Record<string, unknown>;
const obj = (v: unknown): Obj => {
  if (v && typeof v === "object" && !Array.isArray(v)) return v as Obj;
  throw bad();
};
const round = (x: number) => Number(x.toFixed(10));

function num(node: Obj, key: string, path: string[], o: Omit<Input, "path" | "raw" | "shown" | "toRaw"> & Partial<Pick<Input, "shown" | "toRaw">>): Input {
  const raw = node[key];
  if (typeof raw !== "number" || !Number.isFinite(raw)) throw bad();
  return { path: [...path, key], raw, shown: raw, toRaw: (x) => x, ...o };
}

const FIELDS: Record<string, string> = { open: "the opening price", high: "the day's high", low: "the day's low", close: "the closing price", volume: "the trading volume" };
const NOUNS: Record<string, string> = { open: "opening price", high: "daily high", low: "daily low", close: "closing price", volume: "trading volume" };
const OPS: Record<string, string> = { "<": "is below", ">": "is above", crosses_above: "crosses above", crosses_below: "crosses below" };
const TRADING_DAY: [string, string] = ["trading day ago", "trading days ago"];

// The indicator words, with its own period (and days_ago when it has one).
function indicator(o: Obj, path: string[], withAgo: boolean): Part[] {
  const n = NOUNS[typeof o.of === "string" ? o.of : "close"];
  if (!n) throw bad();
  const p = (unit?: string) => num(o, "period", path, { lo: 2, hi: 250, int: true, unit });
  const ago = withAgo && o.days_ago != null ? [num(o, "days_ago", path, { lo: 1, hi: 250, int: true, unit: TRADING_DAY })] : [];
  switch (o.indicator) {
    case "highest":
    case "lowest":
      return [`the ${o.indicator} ${n} of the last `, p("days"), ...(ago.length ? [", ending ", ...ago] : [])];
    case "sma":
      return ["the ", p("-day"), ` average ${n}`, ...(ago.length ? [" as of ", ...ago] : [])];
    case "ema":
      return ["the ", p("-day"), ` exponential average ${n}`, ...(ago.length ? [" as of ", ...ago] : [])];
    case "rsi":
      return ["RSI(", p(), `) of the ${n}`, ...(ago.length ? [" as of ", ...ago] : [])];
  }
  throw bad();
}

// Which unit a bare number gets, from what it is compared with.
function unitFor(other: Obj): Pick<Input, "prefix" | "unit"> {
  if (other.indicator === "rsi") return {};
  return other.field === "volume" || other.of === "volume" ? { unit: "shares" } : { prefix: "$" };
}

function operand(o: Obj, path: string[], other: Obj): Part[] {
  if ("value" in o) return [num(o, "value", path, { lo: 0, hi: 1e12, int: false, ...unitFor(other) })];
  let head: Part[] = [];
  if (o.times != null) {
    const t = o.times;
    if (typeof t !== "number" || !(t > 0)) throw bad();
    const below = t < 1;
    head = [
      num(o, "times", path, {
        lo: 0,
        loOpen: true,
        hi: below ? 100 : 9900,
        hiOpen: below,
        int: false,
        unit: "%",
        shown: round(Math.abs(t - 1) * 100),
        toRaw: (x) => round(below ? 1 - x / 100 : 1 + x / 100),
      }),
      below ? " below " : " above ",
    ];
  }
  if (typeof o.indicator === "string") return [...head, ...indicator(o, path, true)];
  const f = FIELDS[o.field as string];
  if (!f) throw bad();
  const ago = o.days_ago != null ? [" ", num(o, "days_ago", path, { lo: 1, hi: 250, int: true, unit: TRADING_DAY })] : [];
  return [...head, f, ...ago];
}

function condition(c: Obj, path: string[], lead: string, inExit: boolean): Row {
  if ("rule" in c) {
    if (!inExit) throw bad();
    const unit = "%";
    if (c.rule === "max_holding_days") return ["Sell after ", num(c, "value", path, { lo: 2, hi: 250, int: true, unit: ["day", "days"] })];
    if (c.rule === "stop_loss_pct") return ["Sell if it falls ", num(c, "value", path, { lo: 0, loOpen: true, hi: 100, int: false, unit }), " from the buy price"];
    if (c.rule === "gain_target_pct") return ["Take profit at a gain of ", num(c, "value", path, { lo: 0, loOpen: true, hi: 1000, int: false, unit })];
    throw bad();
  }
  const op = OPS[c.op as string];
  if (!op) throw bad();
  const [l, r] = [obj(c.left), obj(c.right)];
  return [lead, ...operand(l, [...path, "left"], r), ` ${op} `, ...operand(r, [...path, "right"], l)];
}

function group(spec: Obj, key: "entry" | "exit", lead: string, title: string): Card {
  const g = obj(spec[key]);
  const kind = Array.isArray(g.all) ? "all" : "any";
  const list = g[kind];
  if (!Array.isArray(list) || list.length === 0 || (kind === "any" && Array.isArray(g.all))) throw bad();
  const rows = list.map((c, i) => condition(obj(c), [key, kind, String(i)], lead, key === "exit"));
  return { id: key, title, joiner: rows.length > 1 ? (kind === "all" ? "All of these" : "Any one of these") : undefined, rows };
}

// Uses the sentences of rules_text when a part is unknown, so nothing is shown as a key, a path or an object.
function safe(build: () => Row[], from: string[], prefix: RegExp): Row[] {
  try {
    return build();
  } catch {
    const found = from.filter((s) => prefix.test(s)).map((s) => [s]);
    return found.length ? found : [["These rules can't be edited here."]];
  }
}

// Core Position (kind "core_position"): four numbers, each inside its own sentence. Limits follow strategy/spec.py.
// The fixed parts of the method are plain sentences with no box. The balance price is never called an average cost.
function coreCards(spec: Obj): Card[] {
  const ticker = typeof spec.ticker === "string" && /^[A-Z0-9.\-]{1,10}$/.test(spec.ticker) ? spec.ticker : "the fund";
  const atr = (key: string) => num(spec, key, [], { lo: 0, loOpen: true, hi: 10, int: false, unit: "× ATR(14)" });
  return [
    {
      id: "money",
      title: "How much",
      rows: [
        ["Hold about ", num(spec, "base", [], { lo: 500, hi: 50000, int: false, prefix: "$" }), ` of ${ticker}, with the same amount as a cash reserve at the start.`],
        ["Each order is about ", num(spec, "m", [], { lo: 0, loOpen: true, hi: 2, int: false }), " × the day's ATR percent × that amount, smaller when the reserve is low."],
      ],
    },
    {
      id: "buy",
      title: "Buy",
      rows: [["Each morning, using prices up to the day before, place a buy order at the balance price minus ", atr("buy_atr"), "."]],
    },
    {
      id: "sell",
      title: "Sell",
      rows: [
        ["Place a sell order at the balance price plus ", atr("sell_atr"), "."],
        ["Half of each sale, or less when the reserve is low, is taken out as income."],
      ],
    },
    {
      id: "fixed",
      title: "Always the same",
      rows: [
        ["The balance price is the base amount divided by the shares held."],
        ["ATR is the average daily price range over the last 14 trading days."],
        ["Orders last one day."],
      ],
    },
  ];
}

export function buildCards(spec: Obj, rules: string[]): Card[] {
  if (spec.kind === "core_position") {
    try {
      return coreCards(spec);
    } catch {
      return [{ id: "core", title: "Core Position", rows: safe(() => { throw bad(); }, rules, /^Hold about/) }];
    }
  }
  const schedule = spec.schedule;
  const daily = schedule === "daily_after_close";
  const buyLead = daily ? "Buy when " : schedule === "overnight" ? "Buy at the close when " : "Buy at the open when ";
  const card = (key: "entry" | "exit", title: string, lead: string, prefix: RegExp, other: () => Row[]): Card => {
    try {
      if (spec[key] != null || daily) return group(spec, key, lead, title);
      return { id: key, title, rows: other() };
    } catch {
      return { id: key, title, rows: safe(() => { throw bad(); }, rules, prefix) };
    }
  };
  const entry = card("entry", "Buy", buyLead, /^Buy /, () => [[schedule === "overnight" ? "Buy at the close every trading day" : "Buy at the open every trading day"]]);
  const exit = card("exit", "Sell", "Sell when ", /^Sell /, () => {
    if (schedule === "overnight") return [["Sell at the next day's open"]];
    if (schedule === "open_to_close") return [["Sell at that same day's close. Nothing is held overnight."]];
    throw bad();
  });

  const tickers = Array.isArray(spec.universe) ? spec.universe.length : 0;
  const sizing: Row[] = [
    ...safe(() => {
      const s = obj(spec.sizing);
      if (s.type !== "percent_of_equity" || tickers < 1) throw bad();
      return [["Put ", num(s, "value", ["sizing"], { lo: 0, loOpen: true, hi: tickers === 1 ? 100 : 10, int: false, unit: "%" }), " of the account in each position"]];
    }, rules, /^Put /),
    ...safe(() => [["Hold at most ", num(spec, "max_positions", [], { lo: 1, hi: 25, int: true, unit: ["position", "positions"] }), " at once"]], rules, /^Hold at most/),
    ...safe(
      () => {
        const lead = "If more stocks qualify than there is room for, ";
        if (spec.rank_by == null) return tickers > 1 ? [[`${lead}take them in the order the tickers are listed.`]] : [];
        const r = obj(spec.rank_by);
        const order = { lowest_first: "lowest first", highest_first: "highest first" }[r.order as string];
        if (!order) throw bad();
        return [[`${lead}rank them by `, ...indicator({ ...r, of: undefined }, ["rank_by"], false), `, ${order}.`]];
      },
      rules,
      /^If more stocks/,
    ),
  ];
  return [entry, exit, { id: "sizing", title: "How much", rows: sizing }];
}
