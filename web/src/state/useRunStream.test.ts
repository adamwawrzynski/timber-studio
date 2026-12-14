import { act, renderHook, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { fixtures } from "../api/fixtures";
import type { AgentEvent } from "../api/types";
import { useRunStream } from "./useRunStream";

const detail = fixtures.run.success;
const events = detail.events;
const upTo = (n: number) => events.filter((e) => e.seq <= n);
const noSleep = () => Promise.resolve();

async function* play(list: AgentEvent[], thenThrow = false): AsyncGenerator<AgentEvent> {
  for (const e of list) yield e;
  if (thenThrow) throw new Error("connection reset");
}

describe("useRunStream", () => {
  it("[WEB-FRONTEND-004.S2] resumes with after=<lastSeq> and ignores replayed events", async () => {
    const subscribe = vi
      .fn()
      .mockImplementationOnce(() => play(upTo(5))) // ends without run.finished
      .mockImplementationOnce(() => play(events.filter((e) => e.seq >= 4))); // replays 4 and 5
    const { result } = renderHook(() => useRunStream(detail.run_id, undefined, { subscribe, sleep: noSleep }));
    await waitFor(() => expect(result.current.run?.status).toBe("completed"));
    expect(subscribe.mock.calls.map((c) => c[1])).toEqual([0, 5]);
    expect(result.current.run?.events.map((e) => e.seq)).toEqual([1, 2, 3, 4, 5, 6, 7, 8]);
    expect(result.current.streamStatus).toEqual({ state: "open" });
  });

  it("[WEB-FRONTEND-004.S4] a sequence gap rebuilds the run from GET /runs/{id}", async () => {
    const subscribe = vi.fn().mockImplementation(() => play([events[0]!, events[1]!, events[4]!]));
    const getRun = vi.fn().mockResolvedValue(detail);
    const { result } = renderHook(() =>
      useRunStream(detail.run_id, undefined, { subscribe, getRun, sleep: noSleep }),
    );
    await waitFor(() => expect(result.current.run?.status).toBe("completed"));
    expect(getRun).toHaveBeenCalledWith(detail.run_id);
    expect(result.current.run?.needsResync).toBe(false);
    expect(result.current.run?.lastSeq).toBe(8);
    expect(subscribe).toHaveBeenCalledTimes(1); // finished in the fold: no further subscription
  });

  it("backs off 500·2^(n-1) ms (max 8 s), then reports lost after five attempts; retryNow resumes", async () => {
    const delays: number[] = [];
    const sleep = (ms: number) => {
      delays.push(ms);
      return Promise.resolve();
    };
    const subscribe = vi
      .fn()
      .mockImplementationOnce(() => play([], true))
      .mockImplementation(() => play([], true));
    const { result } = renderHook(() => useRunStream(detail.run_id, undefined, { subscribe, sleep }));
    await waitFor(() => expect(result.current.streamStatus).toEqual({ state: "lost" }));
    expect(delays).toEqual([500, 1000, 2000, 4000, 8000]);

    subscribe.mockImplementation(() => play(events));
    act(() => result.current.retryNow());
    await waitFor(() => expect(result.current.run?.status).toBe("completed"));
    expect(result.current.streamStatus).toEqual({ state: "open" });
  });

  it("stayOffline stops reconnecting", async () => {
    const subscribe = vi.fn().mockImplementation(() => play([], true));
    const { result } = renderHook(() => useRunStream(detail.run_id, undefined, { subscribe, sleep: noSleep }));
    await waitFor(() => expect(result.current.streamStatus).toEqual({ state: "lost" }));
    const calls = subscribe.mock.calls.length;
    act(() => result.current.stayOffline());
    expect(result.current.streamStatus).toEqual({ state: "offline" });
    await new Promise((r) => setTimeout(r, 20));
    expect(subscribe.mock.calls.length).toBe(calls);
  });
});
