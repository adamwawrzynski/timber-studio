import { act, renderHook, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import type { ReferencesApi } from "./api";
import { useReferences } from "./useReferences";
import type { Reference } from "./types";

const ref = { id: "REF-001" } as Reference;

function fakeApi(over: Partial<ReferencesApi> = {}): ReferencesApi {
  return {
    list: vi.fn().mockResolvedValue([ref]),
    addUrl: vi.fn().mockResolvedValue(ref),
    uploadImage: vi.fn().mockResolvedValue(ref),
    remove: vi.fn().mockResolvedValue(undefined),
    imageUrl: () => "",
    ...over,
  };
}

describe("useReferences", () => {
  it("loads, reloads after an action and reports an API error as text", async () => {
    const api = fakeApi();
    const { result } = renderHook(() => useReferences(api, "p1"));
    await waitFor(() => expect(result.current.references).toEqual([ref]));
    await act(() => result.current.addUrl("https://x.example.com", "style"));
    expect(api.addUrl).toHaveBeenCalledWith("p1", "https://x.example.com", "style");
    expect(api.list).toHaveBeenCalledTimes(2);

    (api.remove as ReturnType<typeof vi.fn>).mockRejectedValue(new ApiError(404, "reference REF-001 not found"));
    await act(() => result.current.remove("REF-001"));
    expect(result.current.error).toBe("reference REF-001 not found");
  });
});
