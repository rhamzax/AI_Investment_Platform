// rules_text is written by code from the spec. It is still shown as plain text, one rule per line.
export function Rules({ text }: { text: string }) {
  return (
    <div className="grid gap-4">
      {text.split("\n").filter(Boolean).map((line, i) => (
        <p key={i} className="max-w-[28em] text-xl font-medium leading-relaxed min-[900px]:text-2xl">
          {line}
        </p>
      ))}
    </div>
  );
}
