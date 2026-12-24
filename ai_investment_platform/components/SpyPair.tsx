import { againstSpy, NONE, signedPct, tone } from "@/lib/format";

// The strategy's return and SPY's for the same dates, side by side at the same size. Colour is a second signal only.
// `points` is the stored vs_spy_points. A missing SPY number shows a dash, never 0.
export function SpyPair({
  strategy,
  spy,
  points,
  label = "Your strategy",
}: {
  strategy: number;
  spy: number | null | undefined;
  points: number | null | undefined;
  label?: string;
}) {
  const big = "text-2xl font-semibold tracking-tight tabular-nums";
  return (
    <div className="grid gap-2">
      <div className="grid grid-cols-2 gap-4">
        <div className="grid gap-1">
          <p className="text-sm text-ink-secondary">{label}</p>
          <p className={`${big} ${tone(strategy)}`}>{signedPct(strategy)}</p>
        </div>
        <div className="grid gap-1">
          <p className="text-sm text-ink-secondary">SPY</p>
          <p className={`${big} ${spy == null ? "text-ink-secondary" : tone(spy)}`}>{spy == null ? NONE : signedPct(spy)}</p>
        </div>
      </div>
      <p className="text-sm text-ink-secondary">{againstSpy(points)}</p>
    </div>
  );
}
