import Link from "next/link";

import { PRIMARY_BTN } from "@/components/AuthCard";

export default function NotFound() {
  return (
    <div className="mx-auto grid w-full max-w-[1160px] gap-4 px-5 py-12 min-[900px]:px-10">
      <h1 className="text-4xl font-semibold tracking-tight">Page not found</h1>
      <p className="max-w-md text-ink-secondary">
        The link may be old, or the strategy was deleted. Strategies are private, so links to other people&rsquo;s
        don&rsquo;t open.
      </p>
      <Link href="/" className={`${PRIMARY_BTN} sm:max-w-xs`}>
        Go home
      </Link>
    </div>
  );
}
