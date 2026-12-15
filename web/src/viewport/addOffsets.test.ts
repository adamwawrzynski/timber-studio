import { describe, expect, it } from "vitest";
import { addOffsets } from "./explode";

describe("addOffsets", () => {
  it("adds the extra displacement per part and leaves the rest alone", () => {
    const base = { A: [1, 2, 3], B: [0, 0, 0] } as Record<string, [number, number, number]>;
    expect(addOffsets(base, { A: [10, 0, -3] })).toEqual({ A: [11, 2, 0], B: [0, 0, 0] });
    expect(addOffsets(base)).toBe(base);
  });
});
