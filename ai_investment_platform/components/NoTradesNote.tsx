import Link from "next/link";

// Shown above the numbers when a test never bought anything.
export function NoTradesNote({ strategyId }: { strategyId: string }) {
  return (
    <div role="note" className="grid gap-2 rounded-2xl bg-warning p-5 text-warning-ink">
      <h2 className="text-base font-semibold">These rules never bought anything</h2>
      <p>So the 0.0% tells you nothing about the idea. Check the buy rule.</p>
      <Link href={`/strategies/${strategyId}/edit`} className="inline-flex min-h-11 items-center font-semibold underline underline-offset-4">
        Edit the rules
      </Link>
    </div>
  );
}
