import type { Part } from "../api/types";

/** A selection survives only while its part exists in the displayed revision. */
export function pruneSelection(parts: Part[], selectedId: string | null): string | null {
  return selectedId !== null && parts.some((p) => p.id === selectedId) ? selectedId : null;
}
