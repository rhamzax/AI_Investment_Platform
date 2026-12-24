import Link from "next/link";

import { Disclaimer } from "@/components/Disclaimer";

export const dynamic = "force-dynamic";

// Paper trading is not built yet: no account, no numbers and no buttons.
export default function PaperPage() {
  return (
    <div className="mx-auto grid w-full max-w-[1160px] gap-6 px-5 py-6 min-[900px]:px-10">
      <h1 className="text-4xl font-semibold leading-tight tracking-tight min-[900px]:text-5xl">Paper trading</h1>
      <div className="grid max-w-xl gap-4">
        <section role="status" className="grid gap-2 rounded-2xl bg-card p-5">
          <h2 className="text-xl font-semibold">Paper trading isn&rsquo;t built yet</h2>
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
