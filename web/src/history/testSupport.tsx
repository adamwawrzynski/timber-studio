// Fakes for the History panel tests.
import { vi } from "vitest";
import { fixtures } from "../api/fixtures";
import type { Revision } from "../api/types";
import { fakeRevisionsApi } from "../revisions/testSupport";
import type { HistoryApi } from "./HistoryPanel";

/** A revision-number -> revision map over the fixture: every revision holds the fixture's three parts. */
const revisionOf = (number: number): Revision => ({ ...fixtures.revision3Parts, id: `r${number}`, number });

export function fakeHistoryApi(over: Partial<HistoryApi> = {}) {
  const base = fakeRevisionsApi();
  return { ...base, getRevision: vi.fn(async (_p: string, n: number) => revisionOf(n)), ...over } as { [K in keyof HistoryApi]: ReturnType<typeof vi.fn> & HistoryApi[K] };
}
