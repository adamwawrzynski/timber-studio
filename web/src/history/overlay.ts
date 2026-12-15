import type { Part, RevisionDiff } from "../api/types";

export type DiffStatus = "added" | "removed" | "modified" | "unchanged";
export type Outline = "solid" | "dashed" | "dotted" | "none";

export interface OverlayPart {
  part: Part;
  status: DiffStatus;
  /** The outline pattern carries the status without colour (grayscale-safe). */
  outline: Outline;
  /** CSS custom property (tokens.css) of the outline colour; null for unchanged parts, which are drawn muted. */
  colorToken: string | null;
}

const LOOK: Record<DiffStatus, Pick<OverlayPart, "outline" | "colorToken">> = {
  added: { outline: "solid", colorToken: "--diff-added" },
  removed: { outline: "dashed", colorToken: "--diff-removed" },
  modified: { outline: "dotted", colorToken: "--diff-modified" },
  unchanged: { outline: "none", colorToken: null },
};

/** B's parts plus A's removed parts, each tagged by its diff status. Pure. */
export function diffOverlay(a: Part[], b: Part[], diff: RevisionDiff): OverlayPart[] {
  const added = new Set(diff.added);
  const modified = new Set(diff.modified.map((m) => m.part_id));
  const tag = (part: Part, status: DiffStatus): OverlayPart => ({ part, status, ...LOOK[status] });
  return [
    ...b.map((p) => tag(p, added.has(p.id) ? "added" : modified.has(p.id) ? "modified" : "unchanged")),
    ...a.filter((p) => diff.removed.includes(p.id)).map((p) => tag(p, "removed")),
  ];
}
