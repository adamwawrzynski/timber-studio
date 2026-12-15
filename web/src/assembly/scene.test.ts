import { describe, expect, it } from "vitest";
import type { AssemblyStep } from "../api/types";
import { assemblyScene } from "./scene";

const step = (index: number, part_id: string, direction: AssemblyStep["direction"] = null, travel_mm: number | null = null): AssemblyStep => ({
  index, part_id, direction, travel_mm, status: "clear", reason: null, blocked_by: null, samples: null, joint_ids: [], tools: [],
});
const steps = [step(0, "A"), step(1, "B", [0, -1, 0], 1000), step(2, "C", [1, 0, 0], 500)];

describe("assemblyScene", () => {
  it("hides the parts of later steps", () => {
    expect([...assemblyScene(steps, 1, 1).hidden]).toEqual(["C"]);
    expect([...assemblyScene(steps, 2, 1).hidden]).toEqual([]);
  });

  it("offsets the moving part against its direction, shrinking to nothing", () => {
    expect(assemblyScene(steps, 1, 0).offsets).toEqual({ B: [0, 1000, 0] });
    expect(assemblyScene(steps, 2, 0.5).offsets).toEqual({ C: [-250, 0, 0] });
    expect(assemblyScene(steps, 1, 1).offsets).toEqual({});
  });

  it("has no offset for the first step", () => {
    expect(assemblyScene(steps, 0, 0).offsets).toEqual({});
  });
});
