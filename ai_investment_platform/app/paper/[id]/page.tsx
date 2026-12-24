import Link from "next/link";

import { Disclaimer } from "@/components/Disclaimer";

export const dynamic = "force-dynamic";

// Paper trading is not built yet: no account, no numbers and no buttons.
export default function PaperPage() {
  return (
    <div className="mx-auto grid w-full max-w-5xl gap-6 px-5 py-6 text-sm min-[900px]:px-6 min-[900px]:py-12">
      <h1 className="text-2xl font-semibold tracking-tight">Paper trading</h1>
      <div className="grid max-w-xl gap-4">
        <section role="status" className="grid gap-2 rounded-2xl border border-line bg-card p-5">
          <h2 className="text-base font-semibold">Paper trading isn&rsquo;t built yet</h2>
          <p className="text-ink-secondary">
            Testing an idea on past prices comes first, and that works today. Paper trading with pretend money will
            come after it.
          </p>
        </section>
        <Link href="/strategies" className="inline-flex min-h-11 items-center font-semibold underline underline-offset-4">
          Back to my strategies
        </Link>
        <Disclaimer />
      </div>
    </div>
  );
}
