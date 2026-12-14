import type { AgentEvent, Message, RunView, StreamStatus } from "../../api/types";

/** One entry of the chat: a stored user message, or the card of a run (rendered from events only). */
export type TranscriptItem =
  | { kind: "user"; message: Message }
  | { kind: "run"; runId: string; number: number; initialEvents: AgentEvent[]; follow: boolean };

export interface RunFeed {
  run: RunView;
  streamStatus: StreamStatus;
  /** Connection-lost actions of the live stream (absent for runs that are not followed). */
  retry?: () => void;
  stayOffline?: () => void;
}

/**
 * Hook injected by the app (group F wires it to `useRunStream`): returns the live view of a run.
 * `initialEvents` are the stored events (fold them first); `follow` is true for a run that is still running,
 * in which case the hook subscribes from `lastSeq` of those events.
 */
export type UseRunFeed = (args: { runId: string; initialEvents: AgentEvent[]; follow: boolean }) => RunFeed;
