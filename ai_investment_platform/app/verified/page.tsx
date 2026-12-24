import Link from "next/link";

export const metadata = { title: "What Verified means · Agentum" };

const H2 = "text-sm font-semibold uppercase tracking-wide text-ink-secondary";

const CHECKS = [
  ["It can’t see the future", "Changing any later price never changes a decision made earlier."],
  ["No hidden borrowing", "Pretend cash never goes below zero."],
  ["A second check agrees", "We run the strategy through a separate, proven model. Every order has to match."],
];

export default function VerifiedPage() {
  return (
    <div className="mx-auto grid w-full max-w-[1160px] gap-8 px-5 py-6 min-[900px]:px-10">
      <div className="grid justify-items-start gap-3">
        <h1 className="text-4xl font-semibold leading-tight tracking-tight min-[900px]:text-5xl">What Verified means</h1>
        <p className="rounded-2xl bg-warning px-4 py-3 font-semibold text-warning-ink" role="note">
          No strategy has been verified yet.
        </p>
        <p className="max-w-xl text-ink-secondary">
          Below is what the check covers, so you know what the badge will mean when a result has it.
        </p>
      </div>

      <div className="grid max-w-xl gap-8">
        <section className="grid gap-3" aria-labelledby="means">
          <h2 id="means" className="sr-only">
            The meaning
          </h2>
          <p className="text-2xl font-semibold leading-snug">
            Verified means this test followed the rules and could not see the future. It never means the strategy will make money.
          </p>
        </section>

        <section className="grid gap-2" aria-labelledby="checks">
          <h2 id="checks" className={H2}>
            What a result needs before it gets the badge
          </h2>
          <ul className="divide-y divide-line">
            {CHECKS.map(([name, text]) => (
              <li key={name} className="grid gap-1 py-3">
                <span className="font-semibold">{name}</span>
                <span className="text-ink-secondary">{text}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="grid gap-2" aria-labelledby="not">
          <h2 id="not" className={H2}>
            What it doesn’t check
          </h2>
          <ul className="grid list-disc gap-1 ps-5">
            <li>Whether the strategy will make money</li>
            <li>Whether the price data is right</li>
            <li>Whether the rules match what you meant. That’s why you see them in plain English.</li>
          </ul>
        </section>

        <section className="grid gap-2" aria-labelledby="unverified">
          <h2 id="unverified" className={H2}>
            Results without the badge
          </h2>
          <p className="text-ink-secondary">
            The checker doesn’t cover everything a strategy can use yet. A result it can’t check has no badge. Its numbers still
            come from the same backtester as every other result.
          </p>
        </section>

        <section className="grid gap-2" aria-labelledby="how">
          <h2 id="how" className={H2}>
            How
          </h2>
          <p className="text-ink-secondary">
            The proofs are written in Lean, a language where a computer checks every step of a maths proof.
          </p>
        </section>

        <p className="text-sm text-ink-secondary">Simulated results, not investment advice.</p>
        <Link href="/strategies" className="inline-flex min-h-11 items-center underline underline-offset-4">
          Back to my strategies
        </Link>
      </div>
    </div>
  );
}
