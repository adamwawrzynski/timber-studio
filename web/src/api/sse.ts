import type { AgentEvent } from "./types";

function parseFrame(frame: string): AgentEvent | null {
  const data: string[] = [];
  for (const line of frame.split("\n")) {
    if (line.startsWith(":")) continue; // comment / keep-alive
    const colon = line.indexOf(":");
    const field = colon === -1 ? line : line.slice(0, colon);
    if (field !== "data") continue; // id/event are redundant: the JSON carries seq and type
    const value = colon === -1 ? "" : line.slice(colon + 1);
    data.push(value.startsWith(" ") ? value.slice(1) : value);
  }
  if (data.length === 0) return null;
  try {
    return JSON.parse(data.join("\n")) as AgentEvent;
  } catch {
    return null; // shortcut: a malformed frame is dropped; the seq gap check triggers a resync
  }
}

/** Yields the run's events from `after` on; ends after `run.finished` or when the body ends. */
export async function* subscribeRun(runId: string, after: number, signal: AbortSignal): AsyncGenerator<AgentEvent> {
  const res = await fetch(`/api/runs/${runId}/events?after=${after}`, {
    signal,
    headers: { Accept: "text/event-stream" },
  });
  if (!res.ok || !res.body) throw new Error(`HTTP ${res.status}`);
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) return;
      buffer = (buffer + decoder.decode(value, { stream: true })).replace(/\r\n/g, "\n");
      let end: number;
      while ((end = buffer.indexOf("\n\n")) !== -1) {
        const event = parseFrame(buffer.slice(0, end));
        buffer = buffer.slice(end + 2);
        if (!event) continue;
        yield event;
        if (event.type === "run.finished") return;
      }
    }
  } finally {
    await reader.cancel().catch(() => undefined);
  }
}
