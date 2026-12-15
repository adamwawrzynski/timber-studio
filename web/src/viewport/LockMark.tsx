import { Edges, Html } from "@react-three/drei";
import { Lock } from "lucide-react";
import { sceneTheme } from "./sceneTheme";

/** A locked part's dashed outline and padlock, drawn as children of its mesh/node (boxes and GLB alike). `padlockAt` is in the node's local space. */
export function LockMark({ padlockAt }: { padlockAt: [number, number, number] }) {
  return (
    <>
      <Edges color={sceneTheme.lock} lineWidth={2} dashed dashSize={0.02} gapSize={0.015} />
      <Html center position={padlockAt} style={{ pointerEvents: "none" }}>
        <Lock size={16} aria-hidden={true} color={sceneTheme.lock} />
      </Html>
    </>
  );
}
