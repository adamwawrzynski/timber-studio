// Typed access to the JSON fixtures (JSON imports widen string literals, hence the casts).
import type { AgentEvent, Config, Message, Project, ProjectSummary, RunDetail, RunSummary, Revision } from "../types";
import budgetExceeded from "./run.budget-exceeded.json";
import configAnthropicKey from "./config.anthropic-key.json";
import configAnthropicNoKey from "./config.anthropic-no-key.json";
import configScripted from "./config.scripted.json";
import errorStep from "./run.error-step.json";
import failed from "./run.failed.json";
import messages from "./messages.json";
import project from "./project.json";
import revision3Parts from "./revision.3-parts.json";
import runs from "./runs.json";
import phases from "./run.phases.json";
import success from "./run.success.json";

export const fixtures = {
  project: project as Project,
  messages: messages as Message[],
  runs: runs as RunSummary[],
  /** Two projects, newest activity first: an empty bookshelf and the plant stand (proj-1, 3 messages). */
  projectList: [
    { id: "proj-2", name: "Bookshelf", created_at: "2026-12-14T11:00:00Z", updated_at: "2026-12-14T11:00:00Z", message_count: 0, revision_count: 0 },
    { id: "proj-1", name: "Plant stand", created_at: "2026-12-14T10:00:00Z", updated_at: "2026-12-14T10:00:00Z", message_count: 3, revision_count: 3 },
  ] as ProjectSummary[],
  revision3Parts: revision3Parts as Revision,
  config: {
    scripted: configScripted as Config,
    anthropicNoKey: configAnthropicNoKey as Config,
    anthropicKey: configAnthropicKey as Config,
  },
  run: {
    success: success as RunDetail,
    errorStep: errorStep as RunDetail,
    budgetExceeded: budgetExceeded as RunDetail,
    failed: failed as RunDetail,
    /** Understand, design, verify, diagnose, redesign, verify_again with recorded decisions (UI v2 schema). */
    phases: phases as RunDetail,
  },
};

export type { AgentEvent };
export { verificationReport, verifyStep } from "./verification";
