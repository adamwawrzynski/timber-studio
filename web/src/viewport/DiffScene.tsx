import { Edges } from "@react-three/drei";
import type { OverlayPart, Outline } from "../history/overlay";
import { PartsScene } from "./PartsScene";
import { sceneTheme } from "./sceneTheme";

const noop = () => {};
const MUTED = 0.3;

// The pattern carries the status without colour: solid / long dashes / short dots (thicker, so dots stay visible).
const PATTERN: Record<Exclude<Outline, "none">, { dashed: boolean; dashSize?: number; gapSize?: number; lineWidth: number }> = {
  solid: { dashed: false, lineWidth: 3 },
  dashed: { dashed: true, dashSize: 0.04, gapSize: 0.025, lineWidth: 3 },
  dotted: { dashed: true, dashSize: 0.006, gapSize: 0.016, lineWidth: 4 },
};

/** B's parts plus A's removed parts (see `diffOverlay`), outlined by diff status; unchanged parts are drawn muted. */
export function DiffScene({ overlay }: { overlay: OverlayPart[] }) {
  const by = (outline: Outline) => overlay.filter((o) => o.outline === outline);
  const scene = (parts: OverlayPart[], extra: Partial<Parameters<typeof PartsScene>[0]>) => (
    <PartsScene parts={parts.map((o) => o.part)} selectedId={null} onSelect={noop} onClear={noop} interactive={false} {...extra} />
  );
  return (
    <>
      {scene(by("none"), { opacity: MUTED })}
      {(["solid", "dashed", "dotted"] as const).map((outline) => {
        const group = by(outline);
        const { dashed, dashSize, gapSize, lineWidth } = PATTERN[outline];
        return (
          <group key={outline}>
            {scene(group, {
              decorate: (part) => <Edges color={sceneTheme.diff[group.find((o) => o.part === part)?.colorToken ?? ""]} lineWidth={lineWidth} dashed={dashed} dashSize={dashSize} gapSize={gapSize} />,
            })}
          </group>
        );
      })}
    </>
  );
}
