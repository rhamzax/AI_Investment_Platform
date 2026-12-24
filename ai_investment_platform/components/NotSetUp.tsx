import { NOT_SET_UP_MESSAGE } from "@/lib/queries";

// Shown when a table the page reads is not in the database yet. No rows are made up in its place.
export function NotSetUp() {
  return (
    <section role="status" className="grid max-w-xl gap-2 self-start rounded-2xl bg-card p-5">
      <h2 className="text-xl font-semibold">{NOT_SET_UP_MESSAGE}</h2>
      <p className="text-ink-secondary">Nothing is lost. This page works once the database has been updated.</p>
    </section>
  );
}
