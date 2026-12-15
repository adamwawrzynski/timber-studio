import { request } from "../api/client";
import type { Requirement } from "./types";

export interface RequirementsApi {
  list(projectId: string): Promise<Requirement[]>;
  patch(projectId: string, id: string, body: { text?: string; priority?: Requirement["priority"] }): Promise<Requirement>;
  confirm(projectId: string, id: string): Promise<Requirement>;
  remove(projectId: string, id: string): Promise<void>;
}

const base = (projectId: string) => `/projects/${projectId}/requirements`;

export const requirementsApi: RequirementsApi = {
  list: (projectId) => request<Requirement[]>("GET", base(projectId)),
  patch: (projectId, id, body) => request<Requirement>("PATCH", `${base(projectId)}/${id}`, body),
  confirm: (projectId, id) => request<Requirement>("POST", `${base(projectId)}/${id}/confirm`),
  remove: async (projectId, id) => {
    await request<unknown>("DELETE", `${base(projectId)}/${id}`);
  },
};
