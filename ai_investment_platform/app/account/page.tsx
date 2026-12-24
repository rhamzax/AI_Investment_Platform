import { ChevronRight } from "lucide-react";
import Link from "next/link";

import { SignOutButton } from "@/components/SignOutButton";
import { fetchUsage, read } from "@/lib/queries";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

const LINK_ROW = "flex min-h-14 items-center justify-between gap-4 py-3";

// Section 9 of the approved pages. Download and delete have no backend yet, so they are left out.
export default async function AccountPage() {
  const db = await createClient();
  const { data } = await db.auth.getUser();
  const loaded = await read(() => fetchUsage(db));
  const usage = loaded.ready ? loaded.data : null; // without the table the Today block is left out
  return (
    <div className="mx-auto grid w-full max-w-[2200px] gap-8 px-5 py-6 min-[900px]:px-10">
      <h1 className="text-4xl font-semibold leading-tight tracking-tight min-[900px]:text-5xl">Account</h1>
      <div className="grid max-w-xl gap-8 min-[1200px]:max-w-5xl min-[1200px]:grid-cols-2 min-[1200px]:gap-x-16">
        <div className="grid gap-1">
          <p className="text-sm text-ink-secondary">Signed in as</p>
          {/* An email address: shown as plain text. */}
          <p className="break-all font-semibold">{data.user?.email ?? "Unknown"}</p>
        </div>

        {usage ? (
          <section aria-labelledby="usage" className="grid gap-2">
            <h2 id="usage" className="text-sm font-semibold uppercase tracking-wide text-ink-secondary">
              Today
            </h2>
            <ul className="divide-y divide-line">
              {[
                ["Ideas left today", usage.ideas],
                ["Backtests left today", usage.backtests],
              ].map(([label, u]) => (
                <li key={label as string}>
                  <Link href="/usage" className={LINK_ROW}>
                    <span className="font-semibold">{label as string}</span>
                    <span className="flex items-center gap-2 tabular-nums">
                      {(u as typeof usage.ideas).limit - (u as typeof usage.ideas).used} of {(u as typeof usage.ideas).limit}
                      <ChevronRight size={20} aria-hidden="true" className="shrink-0 text-ink-secondary" />
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        ) : null}

        <section aria-labelledby="research" className="grid gap-2">
          <h2 id="research" className="text-sm font-semibold uppercase tracking-wide text-ink-secondary">
            Research
          </h2>
          <ul className="divide-y divide-line">
            {[
              ["/holdings", "Holdings"],
              ["/explore", "Explore"],
            ].map(([href, label]) => (
              <li key={href}>
                <Link href={href} className={LINK_ROW}>
                  <span className="font-semibold">{label}</span>
                  <ChevronRight size={20} aria-hidden="true" className="shrink-0 text-ink-secondary" />
                </Link>
              </li>
            ))}
          </ul>
        </section>

        <ul className="divide-y divide-line">
          {[
            ["/verified", "What Verified means"],
            ["/terms", "Terms"],
            ["/privacy", "Privacy"],
          ].map(([href, label]) => (
            <li key={href}>
              <Link href={href} className={LINK_ROW}>
                <span className="font-semibold">{label}</span>
                <ChevronRight size={20} aria-hidden="true" className="shrink-0 text-ink-secondary" />
              </Link>
            </li>
          ))}
        </ul>

        <div className="self-start"><SignOutButton /></div>
        <p className="text-sm text-ink-secondary">Simulated results, not investment advice.</p>
      </div>
    </div>
  );
}
