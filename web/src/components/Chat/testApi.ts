import { vi } from "vitest";
import { ApiError } from "../../api/client";
import { fixtures } from "../../api/fixtures";
import type { ProjectApi } from "../../state/useProject";

export function memoryStorage(initial: Record<string, string> = {}) {
  const data = new Map(Object.entries(initial));
  return {
    getItem: (k: string) => data.get(k) ?? null,
    setItem: (k: string, v: string) => void data.set(k, v),
    removeItem: (k: string) => void data.delete(k),
  };
}

/** Backend double: project-1 with two stored runs (run-1 completed, run-2 failed) unless overridden. */
export function fakeApi(over: Partial<ProjectApi> = {}): { [K in keyof ProjectApi]: ReturnType<typeof vi.fn> & ProjectApi[K] } {
  const base: ProjectApi = {
    getConfig: vi.fn(async () => fixtures.config.scripted),
    listProjects: vi.fn(async () => fixtures.projectList),
    createProject: vi.fn(async () => fixtures.project),
    getProject: vi.fn(async () => ({ project: fixtures.project, current_revision: fixtures.revision3Parts })),
    getMessages: vi.fn(async () => fixtures.messages),
    listRuns: vi.fn(async () => fixtures.runs),
    getRun: vi.fn(async (id: string) => (id === "run-1" ? fixtures.run.success : fixtures.run.failed)),
    startRun: vi.fn(async () => ({ run_id: "run-new" })),
    cancelRun: vi.fn(async () => ({})),
    getRevision: vi.fn(async () => fixtures.revision3Parts),
  };
  return { ...base, ...over } as never;
}

export const notFound = () => new ApiError(404, "Project not found");
