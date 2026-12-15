import type { Part, Vec3 } from "../api/types";

const KINDS = ["box", "cylinder", "tapered_leg"];
const vec3 = (v: unknown): v is Vec3 => Array.isArray(v) && v.length === 3 && v.every((n) => typeof n === "number" && Number.isFinite(n));

/** The parts of an `ask_user` preview as ghost parts; entries that do not validate are dropped (the preview is agent output). */
export function previewParts(raw: unknown): Part[] {
  if (!Array.isArray(raw)) return [];
  const parts: Part[] = [];
  raw.forEach((p: Record<string, unknown> | null, i) => {
    if (!p || typeof p.name !== "string" || typeof p.material !== "string" || typeof p.kind !== "string" || !KINDS.includes(p.kind)) return;
    if (!vec3(p.size_mm) || p.size_mm.some((n) => n <= 0) || !vec3(p.position_mm)) return;
    if (typeof p.color !== "string" || !/^#[0-9a-fA-F]{6}$/.test(p.color)) return;
    parts.push({
      id: `preview-${i + 1}`,
      name: p.name,
      kind: p.kind as Part["kind"],
      size_mm: p.size_mm,
      position_mm: p.position_mm,
      rotation_deg: vec3(p.rotation_deg) ? p.rotation_deg : [0, 0, 0],
      material: p.material,
      color: p.color,
      ...(typeof p.taper_ratio === "number" ? { taper_ratio: p.taper_ratio } : {}),
    });
  });
  return parts;
}
