import type { Part } from "../api/types";

// shortcut: English phrases only, like the rest of the catalog; upgrade with the PL catalog.
const KEEP = /\b(keep|leave|don'?t (?:move|change)|do not (?:move|change)|unchanged|fixed)\b/i;

/** Ids of unlocked, existing parts that a message mentions as `@P-xxx` together with a keep phrase. */
export function suggestLocks(message: string, parts: Part[]): string[] {
  if (!KEEP.test(message)) return [];
  const mentioned = [...new Set([...message.matchAll(/@(P-\d+)/g)].map((m) => m[1]!))];
  return mentioned.filter((id) => parts.some((p) => p.id === id && !p.locked));
}
