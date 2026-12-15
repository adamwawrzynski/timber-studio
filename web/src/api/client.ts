import type {
  Assembly,
  Config,
  Message,
  Project,
  ProjectDetail,
  ProjectSummary,
  Revision,
  RunDetail,
  RevisionDiff,
  RevisionSummary,
  RevisionVerification,
  RunSummary,
  VerificationAnswer,
} from "./types";

export class ApiError extends Error {
  readonly status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/** FastAPI sends `detail` as a string, or (422) as a list of `{msg}` objects. */
function detailMessage(body: unknown, fallback: string): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const msgs = detail.map((d) => (d as { msg?: unknown })?.msg).filter((m): m is string => typeof m === "string");
    if (msgs.length > 0) return msgs.join("; ");
  }
  return fallback;
}

export async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (error) {
    throw new ApiError(0, error instanceof Error ? error.message : "Network error");
  }
  const parsed: unknown = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, detailMessage(parsed, response.statusText));
  return parsed as T;
}

export const getConfig = () => request<Config>("GET", "/config");
export const listProjects = () => request<ProjectSummary[]>("GET", "/projects");
export const createProject = (name: string) => request<Project>("POST", "/projects", { name });
export const getProject = (id: string) => request<ProjectDetail>("GET", `/projects/${id}`);
export const getMessages = (projectId: string) => request<Message[]>("GET", `/projects/${projectId}/messages`);
export const listRuns = (projectId: string) => request<RunSummary[]>("GET", `/projects/${projectId}/runs`);
export const getRevision = (projectId: string, number: number) =>
  request<Revision>("GET", `/projects/${projectId}/revisions/${number}`);
export const startRun = (projectId: string, message: string) =>
  request<{ run_id: string }>("POST", `/projects/${projectId}/runs`, { message });
export const getRun = (runId: string) => request<RunDetail>("GET", `/runs/${runId}`);
export const cancelRun = (runId: string) => request<unknown>("POST", `/runs/${runId}/cancel`);
export const getVerification = (projectId: string) =>
  request<VerificationAnswer>("GET", `/projects/${projectId}/verification`);
export const listRevisions = (projectId: string) => request<RevisionSummary[]>("GET", `/projects/${projectId}/revisions`);
export const restoreRevision = (projectId: string, number: number) =>
  request<Revision>("POST", `/projects/${projectId}/revisions/${number}/restore`);
export const getRevisionDiff = (projectId: string, a: number, b: number) =>
  request<RevisionDiff>("GET", `/projects/${projectId}/revisions/${a}/diff/${b}`);
export const getRevisionVerification = (projectId: string, number: number) =>
  request<RevisionVerification>("GET", `/projects/${projectId}/revisions/${number}/verification`);
export const lockPart = (projectId: string, partId: string, locked: boolean) =>
  request<Revision>("POST", `/projects/${projectId}/parts/${partId}/lock`, { locked });
export const answerQuestion = (runId: string, answer: string) => request<unknown>("POST", `/runs/${runId}/answer`, { answer });
export const getAssembly = (projectId: string, number: number) => request<Assembly>("GET", `/projects/${projectId}/revisions/${number}/assembly`);
