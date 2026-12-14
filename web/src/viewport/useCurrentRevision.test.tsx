import { act, render, renderHook, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { Revision } from "../api/types";
import { fixtures } from "../api/fixtures";
import { Viewport } from "./Viewport";
import { useCurrentRevision } from "./useCurrentRevision";

vi.mock("@react-three/fiber", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@react-three/fiber")>()),
  Canvas: () => <div data-testid="canvas" />,
}));

const rev = (number: number): Revision => ({ ...fixtures.revision3Parts, id: `rev-${number}`, number });

describe("useCurrentRevision", () => {
  it("[WEB-FRONTEND-009.S3] keeps the old revision until the new fetch resolves and on failure shows an alert", async () => {
    let resolve2!: (r: Revision) => void;
    const fetchRevision = vi.fn((n: number): Promise<Revision> => {
      if (n === 1) return Promise.resolve(rev(1));
      if (n === 2) return new Promise((res) => (resolve2 = res));
      return Promise.reject(new Error("boom"));
    });

    const { result, rerender } = renderHook(({ n }) => useCurrentRevision(n, fetchRevision), {
      initialProps: { n: 1 as number | null },
    });
    await waitFor(() => expect(result.current.revision?.number).toBe(1));

    rerender({ n: 2 });
    expect(result.current.revision?.number).toBe(1); // still revision 1 while request 2 is pending
    await act(async () => resolve2(rev(2)));
    expect(result.current.revision?.number).toBe(2);
    expect(result.current.error).toBeNull();

    rerender({ n: 3 });
    await waitFor(() => expect(result.current.error).not.toBeNull());
    expect(result.current.revision?.number).toBe(2); // failure keeps revision 2

    const noop = () => {};
    render(<Viewport parts={[]} selectedId={null} onSelect={noop} onClear={noop} revisionError />);
    expect(screen.getByRole("alert")).toHaveTextContent("Couldn't load the new revision");
  });
});
