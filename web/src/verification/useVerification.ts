import { useEffect, useRef, useState } from "react";
import type * as client from "../api/client";
import type { VerificationAnswer } from "../api/types";

export type VerificationApi = Pick<typeof client, "getVerification">;

/** Current-design verification for the top-bar chip; refetches when the revision or the finished-run count changes. */
export function useVerification(
  api: VerificationApi,
  projectId: string | null,
  revisionNumber: number | null,
  runsFinished: number,
): VerificationAnswer | null {
  const [answer, setAnswer] = useState<VerificationAnswer | null>(null);
  const latest = useRef(0);

  useEffect(() => {
    if (projectId === null || revisionNumber === null) return;
    const mine = ++latest.current;
    api.getVerification(projectId).then(
      (a) => {
        if (mine === latest.current) setAnswer(a);
      },
      () => {}, // keep the last good value: the chip is secondary, no alert
    );
  }, [api, projectId, revisionNumber, runsFinished]);

  return revisionNumber === null ? null : answer;
}
