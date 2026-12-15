import { request } from "../api/client";
import type { ModelCatalog, Provider, RuntimeSettings, SettingsPatch, TestResult } from "./types";

export interface SettingsApi {
  get(): Promise<RuntimeSettings>;
  patch(partial: SettingsPatch): Promise<RuntimeSettings>;
  putKey(provider: Provider, key: string): Promise<unknown>;
  deleteKey(provider: Provider): Promise<unknown>;
  test(): Promise<TestResult>;
  models(): Promise<ModelCatalog>;
  raiseBudget(): Promise<{ max_iterations: number; max_tool_calls: number; raised: boolean }>;
  grantApproval(projectId: string): Promise<unknown>;
}

export const settingsApi: SettingsApi = {
  get: () => request("GET", "/settings"),
  patch: (partial) => request("PATCH", "/settings", partial),
  putKey: (provider, key) => request("PUT", `/settings/keys/${provider}`, { api_key: key }),
  deleteKey: (provider) => request("DELETE", `/settings/keys/${provider}`),
  test: () => request("POST", "/settings/test"),
  models: () => request("GET", "/settings/models"),
  raiseBudget: () => request("POST", "/settings/budget/raise"),
  grantApproval: (projectId) => request("POST", `/projects/${projectId}/approvals`),
};
