import { ChevronRight } from "lucide-react";
import Link from "next/link";

import { SignOutButton } from "@/components/SignOutButton";
import { createClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

const LINK_ROW = "flex min-h-14 items-center justify-between gap-4 py-3";

// Section 9 of the approved pages. Usage, download, delete, terms and privacy have no backend yet, so they are left out.
export default async function AccountPage() {
  const { data } = await (await createClient()).auth.getUser();
  return (
    <div className="mx-auto grid w-full max-w-[1160px] gap-8 px-5 py-6 min-[900px]:px-10">
      <h1 className="text-4xl font-semibold leading-tight tracking-tight min-[900px]:text-5xl">Account</h1>
      <div className="grid max-w-xl gap-8">
        <div className="grid gap-1">
          <p className="text-sm text-ink-secondary">Signed in as</p>
          {/* An email address: shown as plain text. */}
          <p className="break-all font-semibold">{data.user?.email ?? "Unknown"}</p>
        </div>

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

        <SignOutButton />
        <p className="text-sm text-ink-secondary">Simulated results, not investment advice.</p>
      </div>
    </div>
  );
}
