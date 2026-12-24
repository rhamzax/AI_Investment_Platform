import Link from "next/link";

// Headings only. The legal text is not written here: it needs advice first (spec 10.4). Nothing below is a promise.
export function LegalPage({ title, sections }: { title: string; sections: string[] }) {
  const id = (i: number) => `s${i + 1}`;
  return (
    <div className="mx-auto grid w-full max-w-[1160px] gap-6 px-5 py-6 min-[900px]:px-10">
      <div className="grid justify-items-start gap-3">
        <Link href="/" className="inline-flex min-h-11 items-center underline underline-offset-4">
          Back to Agentum
        </Link>
        <h1 className="text-4xl font-semibold leading-tight tracking-tight min-[900px]:text-5xl">{title}</h1>
        <p className="rounded-2xl bg-warning px-4 py-3 font-semibold text-warning-ink" role="note">
          Draft, not legal text yet
        </p>
        <p className="text-ink-secondary">Last updated: not set yet</p>
      </div>

      <div className="grid items-start gap-8 min-[900px]:grid-cols-[14rem_minmax(0,1fr)] min-[900px]:gap-12">
        <nav aria-label="On this page" className="min-[900px]:sticky min-[900px]:top-6">
          <details open className="group">
            <summary className="flex min-h-11 cursor-pointer items-center font-semibold">On this page</summary>
            <ol className="grid list-decimal gap-1 ps-5">
              {sections.map((s, i) => (
                <li key={s}>
                  <a href={`#${id(i)}`} className="inline-flex min-h-8 items-center py-1 underline underline-offset-4">
                    {s}
                  </a>
                </li>
              ))}
            </ol>
          </details>
        </nav>
        <div className="grid max-w-prose gap-6">
          {sections.map((s, i) => (
            <section key={s} id={id(i)} aria-labelledby={`${id(i)}-h`} className="grid scroll-mt-6 gap-2">
              <h2 id={`${id(i)}-h`} className="text-xl font-semibold">
                {i + 1}. {s}
              </h2>
              <p className="text-ink-secondary">[Legal text to be written.]</p>
            </section>
          ))}
        </div>
      </div>
    </div>
  );
}
