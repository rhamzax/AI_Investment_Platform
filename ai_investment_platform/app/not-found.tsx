import Link from "next/link";

import { APP_PRIMARY } from "@/components/AuthCard";

export default function NotFound() {
  return (
    <div className="mx-auto grid w-full max-w-5xl gap-4 px-5 py-6 text-sm min-[900px]:px-6 min-[900px]:py-12">
      <h1 className="text-4xl font-semibold tracking-tight">Page not found</h1>
      <p className="max-w-md text-ink-secondary">
        The link may be old, or the strategy was deleted. Strategies are private, so links to other people&rsquo;s
        don&rsquo;t open.
      </p>
      <Link href="/" className={`${APP_PRIMARY}`}>
        Go home
      </Link>
    </div>
  );
}
