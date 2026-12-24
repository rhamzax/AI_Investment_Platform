// Formats numbers that are already in a row. Nothing here works out a performance number.

const MINUS = "−";

// 0.184 -> "▲ +18.4%", -0.032 -> "▼ −3.2%". The arrow and sign carry the meaning, not colour.
export function signedPct(fraction: number): string {
  const r = Math.round(fraction * 1000) / 10;
  if (r > 0) return `▲ +${r.toFixed(1)}%`;
  if (r < 0) return `▼ ${MINUS}${Math.abs(r).toFixed(1)}%`;
  return "0.0%";
}

// Percentage points, as the backtester wrote them (5.5 -> "▲ +5.5 points"). Not worked out here.
export function signedPoints(points: number): string {
  const r = Math.round(points * 10) / 10;
  if (r > 0) return `▲ +${r.toFixed(1)} points`;
  if (r < 0) return `▼ ${MINUS}${Math.abs(r).toFixed(1)} points`;
  return "0.0 points";
}

// The stored vs_spy_points as a sentence: "19.7 points behind SPY". Not worked out here.
export function againstSpy(points: number | null | undefined): string {
  if (points == null) return NONE;
  const r = Math.round(points * 10) / 10;
  if (r > 0) return `${r.toFixed(1)} points ahead of SPY`;
  if (r < 0) return `${Math.abs(r).toFixed(1)} points behind SPY`;
  return "Level with SPY";
}

// Colour is only a second signal on top of signedPct.
export function tone(fraction: number): string {
  const r = Math.round(fraction * 1000);
  return r > 0 ? "text-good" : r < 0 ? "text-critical" : "text-ink";
}

// Whole dollars, for values the backtester wrote in dollars.
export const usd0 = (v: number) => `$${v.toLocaleString("en-US", { maximumFractionDigits: 0 })}`;

export const plainPct =(fraction: number) => `${(fraction * 100).toFixed(0)}%`;

// Null means the backtester did not give a number: show a dash, never 0.
export const NONE = "–";
export const orNone = (value: number | null | undefined, f: (n: number) => string) => (value == null ? NONE : f(value));

// Numbers from the broker API arrive as strings or numbers. Anything that is not a number shows a dash.
const num = (v: string | number | null | undefined) => (v == null || v === "" || Number.isNaN(Number(v)) ? null : Number(v));
const USD = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const COMPACT = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 2 });

export const usd2 = (v: string | number | null | undefined) => {
  const n = num(v);
  return n == null ? NONE : USD.format(n);
};
export const compact = (v: string | number | null | undefined, prefix = "") => (v == null ? NONE : `${prefix}${COMPACT.format(Number(v))}`);
export const plainNumber = (v: string | number | null | undefined) => {
  const n = num(v);
  return n == null ? NONE : n.toLocaleString("en-US", { maximumFractionDigits: 4 });
};

// An indicator value to `max` decimals (two by default), trailing zeros dropped.
export const decimals = (v: string | number | null | undefined, max = 2) => {
  const n = num(v);
  return n == null ? NONE : n.toLocaleString("en-US", { maximumFractionDigits: max });
};

// Two values side by side at the fewest decimals (two or more) that keep unequal values looking unequal.
export function pairText(a: number | null | undefined, b: number | null | undefined): [string, string] {
  let d = 2;
  while (a != null && b != null && a !== b && d < 6 && decimals(a, d) === decimals(b, d)) d++;
  return [decimals(a, d), decimals(b, d)];
}

// "▲ +$12.40" or "▼ −$3.00". The arrow and sign carry the meaning, not colour.
export function signedUsd(v: string | number | null | undefined): string {
  const n = num(v);
  if (n == null) return NONE;
  const cents = Math.round(n * 100);
  if (cents > 0) return `▲ +${USD.format(cents / 100)}`;
  if (cents < 0) return `▼ ${MINUS}${USD.format(-cents / 100)}`;
  return USD.format(0);
}
export const toneUsd = (v: string | number | null | undefined) => tone(Math.sign(Math.round((num(v) ?? 0) * 100)));

// The API's *_pct fields are percent numbers (1.25 means 1.25%).
export const signedPercent = (pct: string | number | null | undefined) => {
  const n = num(pct);
  return n == null ? NONE : signedPct(n / 100);
};
export const tonePercent = (pct: string | number | null | undefined) => tone((num(pct) ?? 0) / 100);

const DATE = new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeZone: "UTC" });
// A UTC time shown in the reader's own time zone, like "10:42 AM".
const CLOCK = new Intl.DateTimeFormat("en-US", { timeStyle: "short" });
export const clock = (iso: string | null) => (iso ? CLOCK.format(new Date(iso)) : NONE);

export const day = (iso: string | null) => (iso ? DATE.format(new Date(`${iso.slice(0, 10)}T00:00:00Z`)) : NONE);
