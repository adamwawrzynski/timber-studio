import { describe, expect, it } from "vitest";
import { fixtures } from "../api/fixtures";
import type { Part } from "../api/types";
import { diffOverlay } from "./overlay";

const base = fixtures.revision3Parts.parts[0]!;
const part = (id: string): Part => ({ ...base, id });

describe("diff overlay model", () => {
  it("[WEB-FRONTEND-153.S1] status maps to outline pattern and colour token", () => {
    const a = [part("P-REM"), part("P-MOD"), part("P-SAME")];
    const b = [part("P-ADD"), part("P-MOD"), part("P-SAME")];
    const diff = { from: 1, to: 2, added: ["P-ADD"], removed: ["P-REM"], modified: [{ part_id: "P-MOD", fields: ["size_mm"] }], requirements_preserved: null };
    const overlay = diffOverlay(a, b, diff);
    const byId = Object.fromEntries(overlay.map((o) => [o.part.id, o]));
    expect(overlay).toHaveLength(4);
    expect(["P-ADD", "P-REM", "P-MOD", "P-SAME"].map((id) => byId[id]!.outline)).toEqual(["solid", "dashed", "dotted", "none"]);
    const tokens = ["P-ADD", "P-REM", "P-MOD"].map((id) => byId[id]!.colorToken);
    expect(tokens).toEqual(["--diff-added", "--diff-removed", "--diff-modified"]);
    expect(new Set(tokens).size).toBe(3);
    expect(byId["P-SAME"]!.colorToken).toBeNull();
  });
});
