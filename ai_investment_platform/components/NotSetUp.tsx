import { NOT_SET_UP_MESSAGE } from "@/lib/queries";

// Shown when a table the page reads is not in the database yet. No rows are made up in its place.
export function NotSetUp() {
  return (
    <section role="status" className="grid gap-1 self-start rounded-2xl border border-line bg-card p-5">
      <h2 className="text-base font-semibold">{NOT_SET_UP_MESSAGE}</h2>
      <p className="text-ink-secondary">The database is missing the tables for strategies, so ideas can’t be tested or saved. Everything else works.</p>
    </section>
  );
}
