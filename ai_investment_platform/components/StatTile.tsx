import type { LucideIcon } from "lucide-react";

export function StatTile({ label, value, icon: Icon, hint }: { label: string; value: string; icon?: LucideIcon; hint?: string }) {
  return (
    <div className="rounded-2xl border border-line bg-card px-5 py-4">
      <p className="flex items-center gap-1.5 text-xs text-ink-muted">
        {Icon ? <Icon size={16} strokeWidth={2} aria-hidden="true" className="shrink-0" /> : null}
        {label}
      </p>
      <p className="mt-1 text-2xl font-semibold tracking-tight">{value}</p>
      {hint ? <p className="mt-1 text-xs text-ink-secondary">{hint}</p> : null}
    </div>
  );
}
