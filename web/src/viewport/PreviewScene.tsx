import { Edges } from "@react-three/drei";
import type { Part } from "../api/types";
import type { OverlayPart } from "../history/overlay";
import { PartsScene } from "./PartsScene";
import { sceneTheme } from "./sceneTheme";

const noop = () => {};

/** What the question preview draws: nothing while the History diff overlay replaces the model. */
export const ghostsFor = (preview: Part[] | undefined, diffOverlay: OverlayPart[] | null | undefined): Part[] => (diffOverlay ? [] : (preview ?? []));

/** A question's proposed variant: translucent, dashed-edged, never selectable. */
export function PreviewScene({ parts }: { parts: Part[] }) {
  return (
    <PartsScene
      parts={parts}
      selectedId={null}
      onSelect={noop}
      onClear={noop}
      interactive={false}
      opacity={0.45}
      decorate={() => <Edges color={sceneTheme.selection} lineWidth={2} dashed dashSize={0.04} gapSize={0.025} />}
    />
  );
}
