import ReactThreeTestRenderer from "@react-three/test-renderer";
import { fixtures } from "../api/fixtures";
import { Dimensions } from "./Dimensions";
import { describe, expect, it } from "vitest";
import { dimensionLines } from "./dimensionLines";

describe("dimensionLines", () => {
  it("gives one line per axis, as long as the box edge, with extension lines touching the box", () => {
    const lines = dimensionLines([400, 100, 200]);
    expect(lines.map((d) => d.mm)).toEqual([400, 100, 200]);
    for (const d of lines) {
      expect(Math.abs(d.to[d.axis] - d.from[d.axis]) * 1000).toBeCloseTo(d.mm);
      // the extension line starts on the box edge (half size along the axis) and ends on the dimension line
      expect(d.extensions.map(([, end]) => end)).toEqual([d.from, d.to]);
      for (const [start] of d.extensions) expect(Math.abs(start[d.axis])).toBeCloseTo(d.mm / 2000);
    }
  });
});

describe("Dimensions", () => {
  it("draws a line, two extension lines and a label per axis for the selected part", async () => {
    const renderer = await ReactThreeTestRenderer.create(<Dimensions part={fixtures.revision3Parts.parts[0]!} />);
    expect(renderer.scene.findAllByType("Line2")).toHaveLength(9);
  });
});
