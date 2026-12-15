// Mirrors GET /api/settings, /api/settings/models and POST /api/settings/test (add-settings-byok).
export type Provider = "anthropic" | "openai";
export type KeySource = "none" | "environment" | "memory";

export interface RuntimeSettings {
  provider: Provider | "scripted";
  model: string;
  max_iterations: number;
  max_tool_calls: number;
  max_context_turns: number;
  max_context_tokens: number;
  autonomy: "agentic" | "ask";
  detail_level: "basic" | "advanced" | "developer";
  keys: Record<Provider, KeySource>;
  key_status: string;
  ceilings: { max_iterations: number; max_tool_calls: number; max_context_turns: number; max_context_tokens: number };
}

export interface ModelInfo {
  id: string;
  label: string;
  vision: boolean;
  tool_calling: boolean;
  approx_usd_per_iteration: number;
}

export interface ModelCatalog {
  defaults: Record<string, string>;
  providers: Record<string, ModelInfo[]>;
}

export type TestResult = { ok: true } | { ok: false; reason: "no_key" | "invalid_key" | "model_not_found" | "unreachable" | "unavailable" };

export type SettingsPatch = Partial<Pick<RuntimeSettings, "provider" | "model" | "max_iterations" | "max_tool_calls" | "max_context_turns" | "max_context_tokens" | "autonomy" | "detail_level">>;
