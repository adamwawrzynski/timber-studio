import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, answerQuestion, getConfig, getRevisionDiff, getRevisionVerification, listRevisions, lockPart, restoreRevision, startRun } from "./client";

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

afterEach(() => vi.unstubAllGlobals());

describe("api client", () => {
  it("[WEB-FRONTEND-018.S1] maps a 404 detail and a network failure to ApiError", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(json(404, { detail: "project not found" }))
      .mockRejectedValueOnce(new TypeError("Failed to fetch"));
    vi.stubGlobal("fetch", fetchMock);

    await expect(getConfig()).rejects.toMatchObject({ name: "ApiError", status: 404, message: "project not found" });
    const network = await getConfig().catch((e: unknown) => e);
    expect(network).toBeInstanceOf(ApiError);
    expect((network as ApiError).status).toBe(0);
  });

  it("[WEB-FRONTEND-018.S2] joins a 422 detail list into one message", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(json(422, { detail: [{ msg: "field required" }, { msg: "value is not a valid string" }] })),
    );
    await expect(startRun("p1", "")).rejects.toMatchObject({
      status: 422,
      message: "field required; value is not a valid string",
    });
  });

  it("posts JSON to the relative /api base path and returns the parsed body", async () => {
    const fetchMock = vi.fn().mockResolvedValue(json(202, { run_id: "run-9" }));
    vi.stubGlobal("fetch", fetchMock);
    await expect(startRun("p1", "hi")).resolves.toEqual({ run_id: "run-9" });
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/projects/p1/runs",
      expect.objectContaining({ method: "POST", body: JSON.stringify({ message: "hi" }) }),
    );
  });

  it("[WEB-FRONTEND-065.S1] revision history calls hit the documented paths", async () => {
    const fetchMock = vi.fn().mockImplementation(async () => json(200, { ok: true }));
    vi.stubGlobal("fetch", fetchMock);
    await expect(listRevisions("p")).resolves.toEqual({ ok: true });
    await restoreRevision("p", 2);
    await getRevisionDiff("p", 1, 3);
    await getRevisionVerification("p", 2);
    const calls = fetchMock.mock.calls.map(([url, init]) => `${(init as RequestInit).method} ${url as string}`);
    expect(calls).toEqual([
      "GET /api/projects/p/revisions",
      "POST /api/projects/p/revisions/2/restore",
      "GET /api/projects/p/revisions/1/diff/3",
      "GET /api/projects/p/revisions/2/verification",
    ]);
  });

  it("lock and answer calls post their bodies", async () => {
    const fetchMock = vi.fn().mockImplementation(async () => json(200, {}));
    vi.stubGlobal("fetch", fetchMock);
    await lockPart("p", "P-001", true);
    await answerQuestion("run-1", "oak");
    expect(fetchMock).toHaveBeenCalledWith("/api/projects/p/parts/P-001/lock", expect.objectContaining({ method: "POST", body: JSON.stringify({ locked: true }) }));
    expect(fetchMock).toHaveBeenCalledWith("/api/runs/run-1/answer", expect.objectContaining({ method: "POST", body: JSON.stringify({ answer: "oak" }) }));
  });
});
