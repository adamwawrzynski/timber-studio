// Mirrors src/domain/references.py. Raw content never reaches the web: only facts and the interpretation.
export type UseFor = "style" | "dimensions" | "material" | "other";

export interface Reference {
  id: string;
  kind: "url" | "image";
  url: string | null;
  filename: string | null;
  media_type: string | null;
  use_for: UseFor;
  status: "fetched" | "blocked" | "failed";
  blocked_reason: string | null;
  untrusted: true;
  facts: { label: string; value: string }[];
  interpretation: { text: string; confidence: number } | null;
  created_at: string;
}
