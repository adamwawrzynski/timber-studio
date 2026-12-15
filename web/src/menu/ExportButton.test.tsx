import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { verificationReport } from "../api/fixtures";
import type { VerificationAnswer } from "../api/types";
import { ExportButton } from "./ExportButton";

const answer = (verdict: "PASS" | "REPAIR", stale = false): VerificationAnswer => ({ revision_number: 3, report: verificationReport({ revision_number: 3, verdict }), stale });
const glb = () => new Response(new Uint8Array([1, 2, 3]), { status: 200 });

function setup(verification: VerificationAnswer | null, fetchFn = vi.fn<(url: string) => Promise<Response>>(async () => glb())) {
  const save = vi.fn();
  render(<ExportButton projectId="proj-1" projectName="Bookcase" revisionNumber={3} verification={verification} fetchFn={fetchFn} save={save} />);
  return { fetchFn, save };
}

describe("ExportButton", () => {
  it("[WEB-FRONTEND-162.S1] fetches the revision's GLB once and offers Bookcase-rev-03.glb", async () => {
    const { fetchFn, save } = setup(answer("PASS"));
    await userEvent.click(screen.getByRole("button", { name: "Export" }));
    await waitFor(() => expect(save).toHaveBeenCalledTimes(1));
    expect(fetchFn).toHaveBeenCalledTimes(1);
    expect(fetchFn).toHaveBeenCalledWith("/api/projects/proj-1/revisions/3/model.glb");
    expect(save.mock.calls[0]![1]).toBe("Bookcase-rev-03.glb");
    expect(save.mock.calls[0]![0]).toBeInstanceOf(Blob);
  });

  it("[WEB-FRONTEND-162.S2] a 503 shows an alert and downloads nothing", async () => {
    const { save } = setup(answer("PASS"), vi.fn(async () => new Response("", { status: 503 })));
    await userEvent.click(screen.getByRole("button", { name: "Export" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("not available");
    expect(save).not.toHaveBeenCalled();
  });

  it("[WEB-FRONTEND-163.S1] a REPAIR revision gets the concept note and the -concept file name", async () => {
    const { save } = setup(answer("REPAIR"));
    expect(screen.getByText("Concept — not fully verified")).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Export" }));
    await waitFor(() => expect(save).toHaveBeenCalled());
    expect(save.mock.calls[0]![1]).toBe("Bookcase-rev-03-concept.glb");
  });

  it("[WEB-FRONTEND-163.S2] a fresh PASS gives the plain name and no note", async () => {
    const { save } = setup(answer("PASS"));
    expect(screen.queryByText(/Concept/)).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Export" }));
    await waitFor(() => expect(save).toHaveBeenCalled());
    expect(save.mock.calls[0]![1]).toBe("Bookcase-rev-03.glb");
  });
});
