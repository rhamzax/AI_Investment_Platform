import { againstSpy, NONE, signedPct, tone } from "@/lib/format";

// The strategy's return and SPY's for the same dates, side by side at the same size. Colour is a second signal only.
// `points` is the stored vs_spy_points. A missing SPY number shows a dash, never 0.
// `hold` (Core Position): the fund bought and held on the same dates, a third block of the same size.
export function SpyPair({
  strategy,
  spy,
  points,
  label = "Your strategy",
  hold,
}: {
  strategy: number;
  spy: number | null | undefined;
  points: number | null | undefined;
  label?: string;
  hold?: { name: string; value: number | null | undefined };
}) {
  const big = "text-2xl font-semibold tracking-tight tabular-nums";
  const one = (name: string, v: number | null | undefined) => (
    <div className="grid min-w-0 gap-1">
      <p className="text-sm text-ink-secondary">{name}</p>
      <p className={`${big} ${v == null ? "text-ink-secondary" : tone(v)} max-[420px]:text-lg`}>{v == null ? NONE : signedPct(v)}</p>
    </div>
  );
  return (
    <div className="grid gap-2">
      <div className={`grid gap-4 ${hold ? "grid-cols-3 max-[420px]:gap-2" : "grid-cols-2"}`}>
        {one(label, strategy)}
        {one("SPY", spy)}
        {hold ? one(`${hold.name}, held`, hold.value) : null}
      </div>
      <p className="text-sm text-ink-secondary">{againstSpy(points)}</p>
    </div>
  );
}
