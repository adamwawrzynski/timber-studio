import type { RunView } from "../../api/types";

/** Streams into one polite live region; the final message replaces the deltas (the reducer already folded them). */
export function AssistantMessage({ run }: { run: RunView }) {
  if (run.messageOrder.length === 0) return null;
  return (
    <div className="run__answer" aria-live="polite">
      {run.messageOrder.map((id) => (
        <p key={id}>{run.messages[id]?.text}</p>
      ))}
    </div>
  );
}
