// rules_text is written by code from the spec. It is still shown as plain text, one rule per line.
// `reveal` brings the lines in one after another, quickly. With reduced motion they simply appear.
export function Rules({ text, reveal = false, wide = false }: { text: string; reveal?: boolean; wide?: boolean }) {
  return (
    <div className="grid gap-4">
      {text.split("\n").filter(Boolean).map((line, i) => (
        <p
          key={i}
          style={reveal ? ({ "--i": i } as React.CSSProperties) : undefined}
          className={`${wide ? "max-w-[44em]" : "max-w-[28em]"} text-xl font-medium leading-relaxed min-[900px]:text-2xl ${reveal ? "rise" : ""}`}
        >
          {line}
        </p>
      ))}
    </div>
  );
}
