// Hand-mirrored from docs/design/event-contract.md (owned by add-backend-api). Keep in sync with the backend schemas.

export type Vec3 = [number, number, number];

export interface Part {
  id: string;
  name: string;
  kind: "box" | "cylinder" | "tapered_leg";
  size_mm: Vec3;
  position_mm: Vec3;
  rotation_deg: Vec3;
  material: string;
  color: string;
  /** Protected from the agent (add-part-lock); absent in older fixtures. */
  locked?: boolean;
  /** Bottom section as a fraction of the top, `tapered_leg` only. */
  taper_ratio?: number;
}

export interface Revision {
  id: string;
  number: number;
  run_id: string | null;
  summary: string;
  parts: Part[];
  created_at: string;
}

export interface RevisionSummary extends Omit<Revision, "parts"> {
  parts_count: number;
}

export interface Project {
  id: string;
  name: string;
  created_at: string;
}

/** One row of `GET /api/projects` (newest activity first). */
export interface ProjectSummary extends Project {
  updated_at: string;
  message_count: number;
  revision_count: number;
}

export interface ProjectDetail {
  project: Project;
  current_revision: Revision | null;
}

export interface Message {
  id: string;
  project_id: string;
  role: "user" | "assistant";
  text: string;
  run_id: string | null;
  created_at: string;
}

export type RunStatus = "running" | "completed" | "failed" | "cancelled" | "budget_exceeded";

export interface RunSummary {
  run_id: string;
  status: RunStatus;
  created_at: string;
}

export interface RunDetail {
  run_id: string;
  project_id: string;
  status: RunStatus;
  events: AgentEvent[];
}

export interface Config {
  provider: "scripted" | "anthropic" | "openai";
  has_key: boolean;
  // added by add-settings-byok (SETTINGS-004); optional so older fixtures stay valid
  model?: string;
  key_storage?: "memory" | "environment" | null;
  autonomy?: "agentic" | "ask";
  limits?: { max_iterations: number; max_tool_calls: number };
  capabilities?: { live_agent: boolean; byok: boolean; custom_code: boolean };
}

export type StepKind = "tool" | "skill" | "code" | "check" | "plan" | "ask";
export type StepStatus = "ok" | "error";
export type Phase = "understand" | "plan" | "design" | "verify" | "diagnose" | "redesign" | "verify_again";
export type FinishStatus = Exclude<RunStatus, "running">;

export interface Usage {
  input_tokens: number;
  output_tokens: number;
  iterations: number;
  tool_calls: number;
}

interface EventBase {
  seq: number;
  run_id: string;
  project_id: string;
  ts: string;
}

export type AgentEvent = EventBase &
  (
    | { type: "run.started"; payload: { user_message_id: string; provider: Config["provider"]; model: string } }
    | { type: "assistant.delta"; payload: { message_id: string; text: string } }
    | { type: "assistant.message"; payload: { message_id: string; text: string } }
    | {
        type: "step.started";
        payload: {
          step_id: string;
          kind: StepKind;
          name: string;
          phase: Phase | null;
          /** Absent in runs stored before UI v2. */
          decision_id?: string | null;
          input: Record<string, unknown>;
        };
      }
    | { type: "decision.recorded"; payload: { decision_id: string; text: string } }
    | {
        type: "step.finished";
        payload: {
          step_id: string;
          status: StepStatus;
          output: Record<string, unknown>;
          duration_ms: number;
          error: string | null;
          /** The revision the step created or checked; absent in runs stored before UI v2. */
          revision_id?: string | null;
        };
      }
    | {
        type: "revision.created";
        payload: { revision_id: string; number: number; summary: string; step_id: string; parts_changed: string[] };
      }
    | { type: "run.finished"; payload: { status: FinishStatus; error: string | null; usage: Usage } }
  );

export type AgentEventType = AgentEvent["type"];

// ---- verification (add-verdict-ui; shape in docs/design/event-contract.md "Slice 2 additions") ----

export type CheckStatus = "PASS" | "FAIL" | "WARNING" | "NOT_EVALUATED" | "INCONCLUSIVE" | "STALE";
export type Verdict = "PASS" | "REPAIR" | "INCONCLUSIVE";

export interface CheckView {
  check_id: string;
  status: CheckStatus;
  required: boolean;
  message: string;
  part_ids: string[];
}

export interface VerificationReport {
  revision_number: number;
  verdict: Verdict;
  stale: boolean;
  summary: string;
  checks: CheckView[];
}

export interface VerificationAnswer {
  revision_number: number | null;
  report: VerificationReport | null;
  stale: boolean;
}

// ---- revision history (add-revision-history-api) ----

export interface RevisionDiff {
  from: number;
  to: number;
  added: string[];
  removed: string[];
  modified: { part_id: string; fields: string[] }[];
  requirements_preserved: number | null;
}

export interface RevisionVerification {
  revision_number: number;
  report: VerificationReport | null;
  stale: boolean;
}

export interface AssemblyStep {
  index: number;
  part_id: string;
  /** Unit vector of the part's motion into place; null for the first part. */
  direction: Vec3 | null;
  travel_mm: number | null;
  status: "clear" | "blocked" | "inconclusive";
  reason: string | null;
  blocked_by: string | null;
  samples: number | null;
  joint_ids: string[];
  tools: string[];
}

export interface Assembly {
  revision_number: number;
  steps: AssemblyStep[];
}

// ---- view-models shared by the state groups (see design.md "Run view-model") ----

export interface StepView {
  id: string;
  kind: StepKind;
  name: string;
  phase: Phase | null;
  decisionId: string | null;
  revisionId: string | null;
  input: Record<string, unknown>;
  output: Record<string, unknown> | null;
  error: string | null;
  status: "running" | StepStatus;
  durationMs: number | null;
}

export interface RunView {
  runId: string;
  status: RunStatus;
  provider: Config["provider"] | null;
  model: string | null;
  steps: StepView[];
  messages: Record<string, { text: string; final: boolean }>;
  messageOrder: string[];
  revisions: { id: string; number: number; summary: string; stepId: string; partsChanged: string[] }[];
  /** Recorded "why" of tool calls, by decision id (`decision.recorded`). */
  decisions: Record<string, { id: string; text: string }>;
  usage: Usage | null;
  lastSeq: number;
  startedAt: string | null;
  finishedAt: string | null;
  needsResync: boolean;
  error: string | null;
  events: AgentEvent[]; // kept for the drawer's Raw view
}

export type StreamStatus =
  | { state: "open" }
  | { state: "reconnecting"; attempt: number }
  | { state: "lost" }
  | { state: "offline" };
