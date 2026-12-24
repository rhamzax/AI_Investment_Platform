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

// Colour is only a second signal on top of signedPct.
export function tone(fraction: number): string {
  const r = Math.round(fraction * 1000);
  return r > 0 ? "text-good" : r < 0 ? "text-critical" : "text-ink";
}

export const plainPct = (fraction: number) => `${(fraction * 100).toFixed(0)}%`;

const DATE = new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeZone: "UTC" });
export const day = (iso: string) => DATE.format(new Date(`${iso.slice(0, 10)}T00:00:00Z`));
