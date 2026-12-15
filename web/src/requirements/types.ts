export type Priority = "must" | "should" | "could";
export type Source = "user" | "inferred" | "reference";
export type ReqStatus = "confirmed" | "proposed";

/** Mirrors `RequirementView` in src/domain/requirements.py. */
export interface Requirement {
  id: string;
  text: string;
  priority: Priority;
  source: Source;
  status: ReqStatus;
  created_at: string;
  updated_at: string;
  changed_since_revision: boolean;
}
