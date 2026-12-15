import ReactThreeTestRenderer from "@react-three/test-renderer";
import { MOUSE } from "three";
import { describe, expect, it } from "vitest";
import { fixtures } from "../api/fixtures";
import type { Part } from "../api/types";
import { fitCamera, focusCamera, mouseButtonsFor, orbitPose, panPose, viewPose, zoomDistance } from "./cameraMath";
import { explodeOffsets } from "./explode";
import { distanceMm, partGapMm } from "./measure";
import { PartsScene } from "./PartsScene";
import { partToMesh } from "./partToMesh";
import { shortcutAction } from "./shortcuts";

const parts = fixtures.revision3Parts.parts;
const box = (id: string, size: Part["size_mm"], position: Part["position_mm"]): Part => ({
  id, name: id, kind: "box", size_mm: size, position_mm: position, rotation_deg: [0, 0, 0], material: "oak", color: "#B98A4E",
});

describe("camera helpers", () => {
  it("[WEB-FRONTEND-120.S2] left button is rotate for Select and Orbit, pan for Pan, none for Measure; right pans and the wheel zooms", () => {
    expect(mouseButtonsFor("select").LEFT).toBe(MOUSE.ROTATE);
    expect(mouseButtonsFor("orbit").LEFT).toBe(MOUSE.ROTATE);
    expect(mouseButtonsFor("pan").LEFT).toBe(MOUSE.PAN);
    expect(mouseButtonsFor("measure").LEFT).toBeUndefined();
    for (const tool of ["select", "orbit", "pan", "measure"] as const) {
      expect(mouseButtonsFor(tool)).toMatchObject({ MIDDLE: MOUSE.DOLLY, RIGHT: MOUSE.PAN });
    }
  });

  it("[WEB-FRONTEND-120.S3] fit targets the bounding-box centre and keeps the box in view; no parts gives a default", () => {
    const pair = [box("a", [200, 200, 200], [0, 100, 0]), box("b", [200, 200, 200], [1000, 100, 0])];
    const fit = fitCamera(pair, 45);
    expect(fit.target).toEqual([0.5, 0.1, 0]);
    const radius = Math.hypot(1.2, 0.2, 0.2) / 2;
    expect(fit.distance).toBeGreaterThanOrEqual(radius / Math.sin((45 / 2) * (Math.PI / 180)));
    expect(fitCamera([], 45)).toEqual({ target: [0, 0.4, 0], distance: 3 });
    expect(focusCamera(pair[1]!, 45).target).toEqual([1, 0.1, 0]);
  });

  it("views, zoom limits and keyboard moves are plain geometry", () => {
    expect(viewPose("front", [0, 0, 0], 2)[2]).toBeCloseTo(2);
    expect(viewPose("top", [0, 0, 0], 2)[1]).toBeCloseTo(2);
    expect(zoomDistance(1, 0.8)).toBeCloseTo(0.8);
    expect(zoomDistance(0.21, 0.5)).toBe(0.2);
    expect(zoomDistance(19, 2)).toBe(20);
    const orbited = orbitPose([0, 0, 2], [0, 0, 0], 0.5, 0);
    expect(Math.hypot(...orbited)).toBeCloseTo(2);
    expect(orbited[0]).not.toBeCloseTo(0);
    const panned = panPose([0, 0, 2], [0, 0, 0], 0.1, 0);
    expect(panned.target[0]).toBeCloseTo(0.1);
    expect(panned.position[0]).toBeCloseTo(0.1);
  });
});

describe("measure", () => {
  it("[WEB-FRONTEND-120.S4] point distance is shown in mm, part gap is the bounding-box distance", () => {
    expect(distanceMm([0, 0, 0], [0.3, 0.4, 0])).toBe(500);
    expect(distanceMm([0, 0, 0], [0.0123456, 0, 0])).toBe(12.3);
    const a = box("a", [100, 100, 100], [0, 0, 0]);
    expect(partGapMm(a, box("b", [100, 100, 100], [300, 0, 0]))).toBe(200);
    expect(partGapMm(a, box("c", [100, 100, 100], [50, 0, 0]))).toBe(0);
  });
});

describe("explode", () => {
  it("[WEB-FRONTEND-122.S1] factor 0 gives zero offsets and boxes sit exactly where the assembled model puts them", async () => {
    const offsets = explodeOffsets(parts, 0);
    expect(Object.values(offsets).every((o) => o.every((v) => Object.is(v, 0)))).toBe(true);
    const noop = () => {};
    const renderer = await ReactThreeTestRenderer.create(
      <PartsScene parts={parts} selectedId={null} onSelect={noop} onClear={noop} offsetsMm={offsets} />,
    );
    const positions = renderer.scene.findAllByType("Mesh").map((m) => (m.instance as unknown as { position: { toArray: () => number[] } }).position.toArray());
    expect(positions).toEqual(parts.map((p) => partToMesh(p).position));
    const exploded = await ReactThreeTestRenderer.create(
      <PartsScene parts={parts} selectedId={null} onSelect={noop} onClear={noop} offsetsMm={explodeOffsets(parts, 0.5)} />,
    );
    const moved = exploded.scene.findAllByType("Mesh").map((m) => (m.instance as unknown as { position: { toArray: () => number[] } }).position.toArray());
    expect(moved).not.toEqual(positions); // the offsets really reach the meshes
  });

  it("[WEB-FRONTEND-122.S2] offsets run from the assembly centre to each part, scaled by the factor", () => {
    const row = [box("a", [100, 100, 100], [-200, 0, 0]), box("b", [100, 100, 100], [0, 0, 0]), box("c", [100, 100, 100], [200, 0, 0])];
    const offsets = explodeOffsets(row, 0.5);
    expect(offsets.a).toEqual([-100, 0, 0]);
    expect(offsets.b).toEqual([0, 0, 0]);
    expect(offsets.c).toEqual([100, 0, 0]);
  });
});

describe("shortcuts", () => {
  it("[WEB-FRONTEND-125.S1] keys map to actions, and lock needs a handler", () => {
    const ctx = { hasLock: true };
    expect(shortcutAction("v", ctx)).toEqual({ type: "tool", tool: "select" });
    expect(shortcutAction("f", ctx)).toEqual({ type: "fit" });
    expect(shortcutAction("i", ctx)).toEqual({ type: "isolate" });
    expect(shortcutAction("h", ctx)).toEqual({ type: "hide" });
    expect(shortcutAction("l", ctx)).toEqual({ type: "lock" });
    expect(shortcutAction("3", ctx)).toEqual({ type: "view", view: "left" });
    expect(shortcutAction("Escape", ctx)).toEqual({ type: "clear" });
    expect(shortcutAction("?", ctx)).toEqual({ type: "help" });
    expect(shortcutAction("q", ctx)).toBeNull();
    expect(shortcutAction("7", ctx)).toBeNull();
    expect(shortcutAction("l", { hasLock: false })).toBeNull();
  });
});
