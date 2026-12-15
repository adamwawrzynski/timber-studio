import type { AssemblyStep, Vec3 } from "../api/types";

/** What the viewport shows at `index`: parts of later steps hidden, the moving part pulled back along its path by what is left of the slide. */
export function assemblyScene(steps: AssemblyStep[], index: number, progress: number) {
  const hidden = new Set(steps.slice(index + 1).map((s) => s.part_id));
  const offsets: Record<string, Vec3> = {};
  const current = steps[index];
  if (current?.direction && current.travel_mm !== null && progress < 1) {
    const back = current.travel_mm * (1 - progress);
    offsets[current.part_id] = current.direction.map((c) => -c * back + 0) as Vec3; // "+ 0" turns -0 into 0
  }
  return { hidden, offsets };
}
