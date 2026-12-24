// Shown on every M1 page while it reads sample rows (development only).
export function SampleLabel() {
  return (
    <p className="inline-flex min-h-8 items-center rounded-full bg-warning px-3 text-sm font-semibold text-warning-ink">
      Sample data
    </p>
  );
}

export function Disclaimer() {
  return <p className="text-sm text-ink-secondary">Simulated results, not investment advice.</p>;
}
