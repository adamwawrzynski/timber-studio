import { describe, expect, it } from "vitest";
import { fixtures } from "./index";

describe("fixtures follow the event contract", () => {
  for (const [name, run] of Object.entries(fixtures.run)) {
    it(`${name}: gap-free seq, run.started first, one run.finished last, steps paired`, () => {
      const types = run.events.map((e) => e.type);
      expect(run.events.map((e) => e.seq)).toEqual(run.events.map((_, i) => i + 1));
      expect(types[0]).toBe("run.started");
      expect(types.filter((t) => t === "run.finished")).toHaveLength(1);
      expect(types.at(-1)).toBe("run.finished");
      const started = run.events.filter((e) => e.type === "step.started").map((e) => e.payload.step_id);
      const finished = run.events.filter((e) => e.type === "step.finished").map((e) => e.payload.step_id);
      expect(finished).toEqual(started);
    });
  }
});
