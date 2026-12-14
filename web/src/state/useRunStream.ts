import { useCallback, useEffect, useRef, useState } from "react";
import { getRun as apiGetRun } from "../api/client";
import { subscribeRun } from "../api/sse";
import type { AgentEvent, RunDetail, RunView, StreamStatus } from "../api/types";
import { foldEvents, initialRunState, reduce } from "./runReducer";

export const MAX_ATTEMPTS = 5;
const backoffMs = (attempt: number) => Math.min(500 * 2 ** (attempt - 1), 8000);

export interface StreamDeps {
  subscribe?: (runId: string, after: number, signal: AbortSignal) => AsyncIterable<AgentEvent>;
  getRun?: (runId: string) => Promise<RunDetail>;
  sleep?: (ms: number) => Promise<void>; // injectable so tests do not wait
}

const open: StreamStatus = { state: "open" };

/** Follows one run's event stream; resumes from the last seq, resyncs on gaps, gives up after MAX_ATTEMPTS. */
export function useRunStream(runId: string | null, initial?: RunView, deps: StreamDeps = {}) {
  const [run, setRun] = useState<RunView | null>(initial ?? null);
  const [streamStatus, setStatus] = useState<StreamStatus>(open);
  const control = useRef({ retry: () => {}, stop: () => {} });
  const latest = useRef({ deps, initial });
  useEffect(() => {
    latest.current = { deps, initial }; // declared before the stream effect, so it is current when that runs
  });

  useEffect(() => {
    if (!runId) return;
    const { subscribe = subscribeRun, getRun = apiGetRun, sleep = (ms) => new Promise<void>((r) => setTimeout(r, ms)) } =
      latest.current.deps;
    const abort = new AbortController();
    let wake: (() => void) | null = null;
    let current = latest.current.initial?.runId === runId ? latest.current.initial : initialRunState(runId);
    setRun(current);
    setStatus(open);
    control.current = {
      retry: () => wake?.(),
      stop: () => {
        abort.abort();
        wake?.();
        setStatus({ state: "offline" });
      },
    };
    const finished = () => current.status !== "running";
    const markOpen = () => setStatus((s) => (s.state === "open" ? s : open));

    void (async () => {
      let attempt = 0;
      while (!abort.signal.aborted && !finished()) {
        try {
          let resync = false;
          for await (const event of subscribe(runId, current.lastSeq, abort.signal)) {
            current = reduce(current, event);
            setRun(current);
            if (current.needsResync) {
              resync = true;
              break;
            }
            attempt = 0;
            markOpen();
            if (finished()) return;
          }
          if (resync) {
            current = foldEvents(runId, (await getRun(runId)).events);
            setRun(current);
            continue;
          }
        } catch {
          if (abort.signal.aborted) return;
        }
        if (finished()) return;
        attempt += 1;
        if (attempt > MAX_ATTEMPTS) {
          setStatus({ state: "lost" });
          await new Promise<void>((resolve) => (wake = resolve));
          wake = null;
          if (abort.signal.aborted) return;
          attempt = 0;
          markOpen();
          continue;
        }
        setStatus({ state: "reconnecting", attempt });
        await sleep(backoffMs(attempt));
      }
    })();

    return () => {
      abort.abort();
      wake?.();
    };
  }, [runId]);

  const retryNow = useCallback(() => control.current.retry(), []);
  const stayOffline = useCallback(() => control.current.stop(), []);
  return { run, streamStatus, retryNow, stayOffline };
}
