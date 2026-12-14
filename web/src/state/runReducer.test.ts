import { describe, expect, it } from "vitest";
import { fixtures } from "../api/fixtures";
import type { AgentEvent } from "../api/types";
import { foldEvents, initialRunState, reduce, runDurationMs, summarizeOutput } from "./runReducer";

const { success, errorStep, budgetExceeded } = fixtures.run;

describe("runReducer", () => {
  it("[WEB-FRONTEND-005.S1] step goes from running to error with output, error text and duration", () => {
    const [started, startedStep, finishedStep] = errorStep.events;
    let state = reduce(reduce(initialRunState(errorStep.run_id), started!), startedStep!);
    expect(state.steps[0]).toMatchObject({ id: "step-1", status: "running", output: null, durationMs: null });
    state = reduce(state, finishedStep!);
    expect(state.steps[0]).toMatchObject({
      status: "error",
      error: "part P-999 not found",
      output: { error: "part P-999 not found" },
      durationMs: 5,
    });
  });

  it("[WEB-FRONTEND-005.S2] deltas concatenate while streaming and the final message replaces them", () => {
    const events = success.events;
    const upToSecondDelta = foldEvents(success.run_id, events.slice(0, 6));
    const id = upToSecondDelta.messageOrder[0]!;
    const streamed = events.filter((e) => e.type === "assistant.delta").map((e) => e.payload.text as string);
    expect(upToSecondDelta.messages[id]).toEqual({ text: streamed.join(""), final: false });
    const done = foldEvents(success.run_id, events);
    const final = events.find((e) => e.type === "assistant.message")!.payload.text as string;
    expect(done.messages[id]).toEqual({ text: final, final: true });
    expect(done.messageOrder).toEqual([id]);
  });

  it("[WEB-FRONTEND-005.S3] ignores duplicates and unknown types, and flags a gap without applying it", () => {
    const base = foldEvents(success.run_id, success.events.slice(0, 3));
    expect(reduce(base, success.events[1]!)).toBe(base);

    const unknown = { ...success.events[3]!, seq: 4, type: "future.thing", payload: {} } as unknown as AgentEvent;
    const afterUnknown = reduce(base, unknown);
    expect(afterUnknown).toEqual({ ...base, lastSeq: 4 });

    const gap = { ...success.events[3]!, seq: 9 } as AgentEvent;
    const afterGap = reduce(base, gap);
    expect(afterGap.needsResync).toBe(true);
    expect(afterGap.lastSeq).toBe(base.lastSeq);
    expect(afterGap.revisions).toEqual([]);
  });

  it("[WEB-FRONTEND-005.S4] run.finished stores status, usage and the finish timestamp", () => {
    const run = foldEvents(budgetExceeded.run_id, budgetExceeded.events);
    expect(run.status).toBe("budget_exceeded");
    expect(run.usage).toMatchObject({ iterations: 8, tool_calls: 8 });
    expect(run.finishedAt).toBe(budgetExceeded.events.at(-1)!.ts);
    expect(runDurationMs(run)).toBe(
      Date.parse(budgetExceeded.events.at(-1)!.ts) - Date.parse(budgetExceeded.events[0]!.ts),
    );
  });

  it("summarizeOutput prefers output.summary and truncates compact JSON to 60 chars", () => {
    expect(summarizeOutput({ summary: "added P-001" })).toBe("added P-001");
    const long = summarizeOutput({ text: "x".repeat(200) });
    expect(long).toHaveLength(60);
    expect(long.endsWith("…")).toBe(true);
    expect(summarizeOutput({ a: 1 })).toBe('{"a":1}');
  });
});
