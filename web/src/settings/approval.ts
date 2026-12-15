import type { RunView } from "../api/types";

export const needsApproval = (run: RunView): boolean => run.steps.some((s) => s.error?.startsWith("approval_required:"));
