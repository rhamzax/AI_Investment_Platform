"use client";

import { useRef, useState } from "react";

import { PRIMARY_BTN } from "@/components/AuthCard";
import { FIELD } from "@/components/IdeaForm";

export type PickOption = { value: string; label: string; group: string };

// Phones: a button that opens the drawn bottom sheet. Desktop: a plain menu. One value, sent by the hidden input.
export function VersionPicker({
  name,
  label,
  options,
  initial,
}: {
  name: "a" | "b";
  label: string;
  options: PickOption[];
  initial: string;
}) {
  const [value, setValue] = useState(initial);
  const sheet = useRef<HTMLDialogElement>(null);
  const groups = [...new Set(options.map((o) => o.group))];
  const chosen = options.find((o) => o.value === value);
  const heading = `Choose ${name.toUpperCase()}`;

  return (
    <div className="grid gap-1.5">
      <input type="hidden" name={name} value={value} />
      <label htmlFor={`${name}-menu`} className="text-sm font-semibold">
        {label}
      </label>

      <select
        id={`${name}-menu`}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        className={`${FIELD} hidden min-h-12 min-[900px]:block`}
      >
        <option value="" disabled>
          Choose a version
        </option>
        {groups.map((g) => (
          <optgroup key={g} label={g}>
            {options.filter((o) => o.group === g).map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </optgroup>
        ))}
      </select>

      <button
        type="button"
        onClick={() => sheet.current?.showModal()}
        aria-haspopup="dialog"
        className="grid min-h-14 rounded-2xl bg-card px-3 py-2 text-start min-[900px]:hidden"
      >
        <span className="text-sm text-ink-secondary">{chosen ? chosen.group : "Not chosen yet"}</span>
        <span className="font-semibold">{chosen ? `${chosen.label} ▾` : "Choose a version ▾"}</span>
      </button>

      {/* showModal gives the sheet its focus trap, Escape to close and a dimmed page behind. */}
      <dialog
        ref={sheet}
        aria-labelledby={`${name}-sheet`}
        className="fixed inset-x-0 bottom-0 top-auto m-0 max-h-[85dvh] w-full max-w-none overflow-y-auto rounded-t-3xl bg-card p-4 pb-6 text-ink backdrop:bg-black/50 min-[900px]:hidden"
      >
        <div className="grid gap-4">
          <h2 id={`${name}-sheet`} className="text-xl font-semibold">
            {heading}
          </h2>
          {groups.map((g) => (
            <fieldset key={g} className="grid gap-2">
              <legend className="mb-2 text-sm font-semibold uppercase tracking-wide text-ink-secondary">{g}</legend>
              {options.filter((o) => o.group === g).map((o) => (
                <label
                  key={o.value}
                  className="flex min-h-14 cursor-pointer items-center gap-3 rounded-2xl bg-page px-4 py-3 has-[:checked]:outline-2 has-[:checked]:outline-accent"
                >
                  <input
                    type="radio"
                    name={`${name}-sheet-choice`}
                    checked={value === o.value}
                    onChange={() => setValue(o.value)}
                    className="size-5 accent-accent"
                  />
                  {o.label}
                </label>
              ))}
            </fieldset>
          ))}
          <p className="text-sm text-ink-secondary">Drafts are not listed: they have no results yet.</p>
          <button type="button" onClick={() => sheet.current?.close()} className={PRIMARY_BTN}>
            Done
          </button>
        </div>
      </dialog>
    </div>
  );
}
