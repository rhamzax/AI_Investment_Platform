// A chart line drawn over and over while a test runs. Same size as the real chart, so nothing jumps when it arrives.
// The line is decoration: it is not data and shows no numbers. With reduced motion it stays still, partly drawn.
export function RunningChart() {
  return (
    <svg viewBox="0 0 640 240" aria-hidden="true" className="h-auto w-full rounded-2xl bg-card">
      <path d="M8 232H632M8 120H632M8 8H632" fill="none" strokeWidth={1} className="stroke-neutral-surface" />
      <path
        d="M8 200 C60 190 80 150 130 160 S200 210 250 150 S330 90 380 120 S470 60 520 80 S590 40 632 30"
        pathLength={1}
        fill="none"
        strokeWidth={3}
        strokeLinecap="round"
        className="draw-loop stroke-chart-line"
      />
    </svg>
  );
}
