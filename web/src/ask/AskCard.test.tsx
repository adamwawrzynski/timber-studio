import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/client";
import type { AgentEvent } from "../api/types";
import { viewFromEvents } from "../components/Chat/testRunView";
import { AskCard } from "./AskCard";

const ev = (seq: number, e: Pick<AgentEvent, "type" | "payload">): AgentEvent => ({ seq, run_id: "run-1", project_id: "p", ts: "2026-12-14T10:00:00Z", ...e }) as AgentEvent;
const started = (name = "ask_user", input: Record<string, unknown> = { question: "Oak or pine?", options: ["Oak", "Pine"] }) =>
  ev(1, { type: "step.started", payload: { step_id: "s1", kind: "tool", name, phase: null, input } });
const finished = ev(2, { type: "step.finished", payload: { step_id: "s1", status: "ok", output: { answer: "Oak" }, duration_ms: 3, error: null } });
const runningRun = (...events: AgentEvent[]) => viewFromEvents("run-1", events);

describe("question card", () => {
  it("[WEB-FRONTEND-080.S1] options and text answer the question, the card is disabled while pending", async () => {
    let release: (v: unknown) => void = () => {};
    const answerQuestion = vi.fn(() => new Promise((resolve) => (release = resolve)));
    const first = render(<AskCard run={runningRun(started())} api={{ answerQuestion }} />);
    expect(screen.getByRole("group", { name: "Oak or pine?" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Oak" }));
    expect(answerQuestion).toHaveBeenCalledWith("run-1", "Oak");
    expect(screen.getByRole("button", { name: "Pine" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Send answer" })).toBeDisabled();
    release({});
    await waitFor(() => expect(screen.getByText("Answer sent.")).toBeInTheDocument());
    first.unmount();

    const second = vi.fn(async () => ({}));
    render(<AskCard run={runningRun(started("ask_user", { question: "Which wood?" }))} api={{ answerQuestion: second }} />);
    await userEvent.type(screen.getByRole("textbox", { name: "Your answer" }), "ash");
    await userEvent.click(screen.getByRole("button", { name: "Send answer" }));
    expect(second).toHaveBeenCalledWith("run-1", "ash");
  });

  it("[WEB-FRONTEND-080.S2] blank text cannot be sent and a failure stays on the card", async () => {
    const answerQuestion = vi.fn().mockRejectedValue(new ApiError(409, "no question is waiting"));
    render(<AskCard run={runningRun(started("ask_user", { question: "Which wood?" }))} api={{ answerQuestion }} />);
    const send = screen.getByRole("button", { name: "Send answer" });
    expect(send).toBeDisabled();
    await userEvent.type(screen.getByRole("textbox", { name: "Your answer" }), "   ");
    expect(send).toBeDisabled();
    await userEvent.type(screen.getByRole("textbox", { name: "Your answer" }), "ash");
    await userEvent.click(send);
    expect(await screen.findByRole("alert")).toHaveTextContent("no question is waiting");
    expect(screen.getByRole("button", { name: "Send answer" })).toBeEnabled();
  });

  it("[WEB-FRONTEND-080.S3] only a running question shows a card", () => {
    const api = { answerQuestion: vi.fn() };
    const { container, rerender } = render(<AskCard run={runningRun(started(), finished)} api={api} />);
    expect(container).toBeEmptyDOMElement();
    rerender(<AskCard run={runningRun(started("add_part", {}))} api={api} />);
    expect(container).toBeEmptyDOMElement();
    const done = runningRun(started(), ev(3, { type: "run.finished", payload: { status: "cancelled", error: null, usage: { input_tokens: 0, output_tokens: 0, iterations: 1, tool_calls: 1 } } }));
    rerender(<AskCard run={done} api={api} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("[WEB-FRONTEND-080.S4] Propose it yourself skips the questions", async () => {
    let release: (v: unknown) => void = () => {};
    const answerQuestion = vi.fn(() => new Promise((resolve) => (release = resolve)));
    render(<AskCard run={runningRun(started())} api={{ answerQuestion }} />);
    await userEvent.click(screen.getByRole("button", { name: "Propose it yourself" }));
    expect(answerQuestion).toHaveBeenCalledWith("run-1", "__skip__");
    expect(screen.getByRole("button", { name: "Propose it yourself" })).toBeDisabled();
    release({});
    await waitFor(() => expect(screen.getByText("Answer sent.")).toBeInTheDocument());
  });
});
