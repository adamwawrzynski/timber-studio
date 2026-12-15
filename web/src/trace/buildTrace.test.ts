import { describe, expect, it } from "vitest";
import { initialRunState, reduce, foldEvents } from "../state/runReducer";
import { buildTrace } from "./buildTrace";
import { sampleRun } from "./testEvents";

describe("buildTrace", () => {
  it("[WEB-FRONTEND-170.S1] live and reloaded events give the same model", () => {
    const events = sampleRun();
    const live = events.reduce(reduce, initialRunState("run-1")); // one event at a time, as the SSE stream delivers them
    expect(buildTrace(live.events)).toEqual(buildTrace(foldEvents("run-1", events).events));
    expect(buildTrace(events).items.length).toBeGreaterThan(0);
  });

  it("[WEB-FRONTEND-171.S1] events land in their lanes", () => {
    const m = buildTrace(sampleRun());
    const count = (lane: string) => m.lanes[lane as keyof typeof m.lanes].length;
    expect([count("you"), count("decisions"), count("tools"), count("skills"), count("gate"), count("revisions")]).toEqual([1, 1, 1, 0, 1, 1]);
    expect(m.lanes.tools[0]).toMatchObject({ name: "add_part", status: "ok", durationMs: 7, stepId: "step-1" });
    expect(m.lanes.gate[0]).toMatchObject({ durationMs: 250 });
    expect(m.lanes.revisions[0]).toMatchObject({ revisionNumber: 1 });
    expect(m.items.map((i) => i.seq)).toEqual([1, 2, 3, 5, 7]);
  });
});
