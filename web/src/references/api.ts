import { request } from "../api/client";
import type { Reference, UseFor } from "./types";

export interface ReferencesApi {
  list(projectId: string): Promise<Reference[]>;
  addUrl(projectId: string, url: string, useFor: UseFor): Promise<Reference>;
  uploadImage(projectId: string, file: File, useFor: UseFor): Promise<Reference>;
  remove(projectId: string, id: string): Promise<void>;
  imageUrl(projectId: string, id: string): string;
}

/** Plain base64 of the file bytes (no data-URL prefix), as the backend expects. */
async function toBase64(file: File): Promise<string> {
  const bytes = new Uint8Array(await file.arrayBuffer());
  let binary = "";
  for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(binary);
}

export const referencesApi: ReferencesApi = {
  list: (projectId) => request<Reference[]>("GET", `/projects/${projectId}/references`),
  addUrl: (projectId, url, useFor) => request<Reference>("POST", `/projects/${projectId}/references`, { url, use_for: useFor }),
  uploadImage: async (projectId, file, useFor) =>
    request<Reference>("POST", `/projects/${projectId}/references/image`, {
      filename: file.name,
      media_type: file.type,
      data_base64: await toBase64(file),
      use_for: useFor,
    }),
  remove: async (projectId, id) => {
    await request<unknown>("DELETE", `/projects/${projectId}/references/${id}`);
  },
  imageUrl: (projectId, id) => `/api/projects/${projectId}/references/${id}/image`,
};
