import { sentences } from "@/lib/rulesText";

// rules_text is written by code from the spec. It is still shown as plain text, one sentence per row.
// `reveal` brings the rows in one after another, quickly. With reduced motion they simply appear.
export function Rules({ text, reveal = false, wide = false }: { text: string; reveal?: boolean; wide?: boolean }) {
  return (
    <ul className="grid list-disc gap-3 ps-5">
      {sentences(text).map((line, i) => (
        <li
          key={i}
          style={reveal ? ({ "--i": i } as React.CSSProperties) : undefined}
          className={`${wide ? "max-w-[44em]" : "max-w-[28em]"} text-base leading-relaxed ${reveal ? "rise" : ""}`}
        >
          {line}
        </li>
      ))}
    </ul>
  );
}
