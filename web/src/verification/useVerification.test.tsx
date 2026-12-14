import { act, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { verificationReport } from "../api/fixtures";
import type { VerificationAnswer } from "../api/types";
import { TopBar } from "../components/TopBar";
import { useVerification, type VerificationApi } from "./useVerification";

const answer = (over: Partial<VerificationAnswer> = {}): VerificationAnswer => ({
  revision_number: 6,
  report: verificationReport(),
  stale: false,
  ...over,
});

function Bar({ api, rev, finished = 0 }: { api: VerificationApi; rev: number | null; finished?: number }) {
  const verification = useVerification(api, "project-1", rev, finished);
  return <TopBar projectName="Plant stand" revisionNumber={rev} verification={verification} />;
}

const fakeVerificationApi = (getVerification: VerificationApi["getVerification"]): VerificationApi => ({ getVerification });

describe("useVerification", () => {
  it("[WEB-FRONTEND-034.S2] a newer revision turns the chip stale and is requested again for that reason", async () => {
    const getVerification = vi
      .fn<VerificationApi["getVerification"]>()
      .mockResolvedValueOnce(answer())
      .mockResolvedValueOnce(answer({ revision_number: 7, stale: true, report: verificationReport({ stale: true, verdict: "INCONCLUSIVE" }) }));
    const api = fakeVerificationApi(getVerification);
    const { rerender } = render(<Bar api={api} rev={6} />);
    const status = await screen.findByRole("status");
    expect(await screen.findByText("Pass")).toBeInTheDocument();
    expect(status).toHaveTextContent("Pass");
    expect(getVerification).toHaveBeenCalledTimes(1);
    rerender(<Bar api={api} rev={7} />);
    expect(await screen.findByText("Stale")).toBeInTheDocument();
    expect(screen.queryByText("Pass")).not.toBeInTheDocument();
    expect(screen.getByText("Rev.06", { selector: "s" })).toBeInTheDocument();
    expect(getVerification).toHaveBeenCalledTimes(2);
    expect(getVerification).toHaveBeenLastCalledWith("project-1");
  });

  it("[WEB-FRONTEND-034.S4] a run ending refreshes the chip and a failed refresh keeps the last value", async () => {
    const getVerification = vi
      .fn<VerificationApi["getVerification"]>()
      .mockResolvedValueOnce(answer())
      .mockResolvedValueOnce(answer({ report: verificationReport({ verdict: "INCONCLUSIVE" }) }))
      .mockRejectedValueOnce(new TypeError("Failed to fetch"));
    const api = fakeVerificationApi(getVerification);
    const { rerender } = render(<Bar api={api} rev={6} finished={0} />);
    expect(await screen.findByText("Pass")).toBeInTheDocument();
    rerender(<Bar api={api} rev={6} finished={1} />);
    expect(await screen.findByText("Inconclusive")).toBeInTheDocument();
    rerender(<Bar api={api} rev={6} finished={2} />);
    await act(async () => {});
    expect(getVerification).toHaveBeenCalledTimes(3);
    expect(screen.getByText("Inconclusive")).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("drops a response that a newer request superseded", async () => {
    let resolveFirst!: (a: VerificationAnswer) => void;
    const getVerification = vi
      .fn<VerificationApi["getVerification"]>()
      .mockImplementationOnce(() => new Promise((r) => (resolveFirst = r)))
      .mockResolvedValueOnce(answer({ report: verificationReport({ verdict: "REPAIR" }) }));
    const api = fakeVerificationApi(getVerification);
    const { rerender } = render(<Bar api={api} rev={6} finished={0} />);
    rerender(<Bar api={api} rev={6} finished={1} />);
    expect(await screen.findByText("Needs repair")).toBeInTheDocument();
    await act(async () => resolveFirst(answer()));
    expect(screen.getByText("Needs repair")).toBeInTheDocument();
    expect(screen.queryByText("Pass")).not.toBeInTheDocument();
  });
});
