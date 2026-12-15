import type { RunView } from "../api/types";

export const toolCallsUsed = (run: RunView): number => run.steps.filter((s) => s.kind === "tool").length;
