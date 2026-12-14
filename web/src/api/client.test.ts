import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, getConfig, startRun } from "./client";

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
});
