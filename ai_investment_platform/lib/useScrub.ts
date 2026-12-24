"use client";

import { useState } from "react";

// Drag, tap or arrow keys to pick one of `n` points on a chart drawn `width` units wide with `pad` units of margin.
// Shared by every chart. Spread `props(label, valueText)` on the <svg>.
// `ctl` hands the pick to the parent, so a chart and a panel beside it show the same point.
export function useScrub(n: number, width: number, pad: number, padEnd = pad, ctl?: { index: number; set: (i: number) => void }) {
  const [picked, setPicked] = useState<number | null>(null);
  const i = Math.max(0, Math.min(ctl ? ctl.index : (picked ?? n - 1), n - 1));

  const go = (k: number) => {
    const c = Math.max(0, Math.min(n - 1, k));
    if (ctl) ctl.set(c);
    else setPicked(c);
  };
  const fromPointer = (ev: React.PointerEvent<SVGSVGElement>) => {
    const r = ev.currentTarget.getBoundingClientRect();
    go(Math.round(((((ev.clientX - r.left) / r.width) * width - pad) / (width - pad - padEnd)) * (n - 1)));
  };
  const onKey = (ev: React.KeyboardEvent) => {
    const next: Record<string, number> = { ArrowLeft: i - 1, ArrowDown: i - 1, ArrowRight: i + 1, ArrowUp: i + 1, Home: 0, End: n - 1 };
    if (ev.key === "Escape") setPicked(null);
    else if (ev.key in next) go(next[ev.key]);
    else return;
    ev.preventDefault();
  };

  const props = (label: string, valueText: string) => ({
    role: "slider" as const,
    tabIndex: 0,
    "aria-label": label,
    "aria-valuemin": 0,
    "aria-valuemax": n - 1,
    "aria-valuenow": i,
    "aria-valuetext": valueText,
    onKeyDown: onKey,
    onPointerDown: (ev: React.PointerEvent<SVGSVGElement>) => {
      ev.currentTarget.setPointerCapture(ev.pointerId);
      fromPointer(ev);
    },
    onPointerMove: (ev: React.PointerEvent<SVGSVGElement>) => {
      if (ev.pointerType === "mouse" || ev.buttons) fromPointer(ev);
    },
    onPointerLeave: (ev: React.PointerEvent<SVGSVGElement>) => {
      if (ev.pointerType === "mouse" && !ev.buttons) setPicked(null);
    },
    style: { touchAction: "pan-y" as const },
  });

  return { i, props };
}
