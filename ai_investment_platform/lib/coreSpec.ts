// A stored spec is a Core Position spec when it says so. A spec with no `kind` is a rules spec (docs/design/M1-24.md).
export const isCore = (spec: Record<string, unknown> | null | undefined) => spec?.kind === "core_position";
