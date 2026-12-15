// Fakes and a host for the revision button/popover tests.
import { useState } from "react";
import { vi } from "vitest";
import { fixtures, verificationReport } from "../api/fixtures";
import type { Revision, RevisionDiff, RevisionSummary, RevisionVerification, VerificationAnswer, VerificationReport } from "../api/types";
import { TopBar } from "../components/TopBar";
import type { RevisionsApi } from "./RevisionPopover";

export const summaries: RevisionSummary[] = [1, 2, 3].map((n) => ({
  id: `r${n}`,
  number: n,
  run_id: null,
  summary: `Summary ${n}`,
  parts_count: n + 1,
  created_at: "2026-12-14T10:00:00Z",
}));

export const restored: Revision = { ...fixtures.revision3Parts, id: "r4", number: 4, summary: "Restored from Rev.01" };

export const diff: RevisionDiff = {
  from: 1,
  to: 3,
  added: ["P-009"],
  removed: ["P-001"],
  modified: [
    { part_id: "P-002", fields: ["position_mm"] },
    { part_id: "P-003", fields: ["size_mm"] },
  ],
  requirements_preserved: null,
};

export function fakeRevisionsApi(over: Partial<RevisionsApi> = {}) {
  const base: RevisionsApi = {
    listRevisions: vi.fn(async () => summaries),
    restoreRevision: vi.fn(async () => restored),
    getRevisionDiff: vi.fn(async () => diff),
    getRevisionVerification: vi.fn(async (_p: string, n: number): Promise<RevisionVerification> => ({
      revision_number: n,
      report: verificationReport({ revision_number: n, verdict: "REPAIR" }),
      stale: false,
    })),
  };
  return { ...base, ...over } as { [K in keyof RevisionsApi]: ReturnType<typeof vi.fn> & RevisionsApi[K] };
}

export const answerOf = (report: VerificationReport | null, stale = false): VerificationAnswer => ({
  revision_number: report?.revision_number ?? 3,
  report,
  stale,
});

/** A top bar whose current revision follows restores, like the app does through adoptRevision. */
export function Host({ api, verification, onOpenHistory }: { api: RevisionsApi; verification: VerificationAnswer | null; onOpenHistory?: () => void }) {
  const [rev, setRev] = useState(3);
  return (
    <TopBar
      projectName="Plant stand"
      revisionNumber={rev}
      verification={verification}
      revisions={{ api, projectId: "p", onRestored: (r) => setRev(r.number), onOpenHistory }}
    />
  );
}
