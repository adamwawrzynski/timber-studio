import { useEffect, useRef, useState } from "react";
import type { Revision } from "../api/types";

/**
 * Displayed revision for a target number: the previous revision stays until the new fetch succeeds,
 * a failed fetch keeps it and reports `error`. A newer target supersedes an in-flight request.
 */
export function useCurrentRevision(
  number: number | null,
  fetchRevision: (n: number) => Promise<Revision>,
  initial: Revision | null = null,
): { revision: Revision | null; error: Error | null } {
  const [revision, setRevision] = useState<Revision | null>(initial);
  const [error, setError] = useState<Error | null>(null);
  const shown = useRef<number | null>(initial?.number ?? null);

  useEffect(() => {
    if (number === null || number === shown.current) return;
    let live = true;
    fetchRevision(number).then(
      (next) => {
        if (!live) return;
        shown.current = next.number;
        setRevision(next);
        setError(null);
      },
      (err: unknown) => {
        if (live) setError(err instanceof Error ? err : new Error(String(err)));
      },
    );
    return () => {
      live = false;
    };
  }, [number, fetchRevision]);

  return { revision, error };
}
