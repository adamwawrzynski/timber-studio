import { useId, useState } from "react";
import { ApiError } from "../api/client";
import type * as client from "../api/client";
import type { Part, RunView } from "../api/types";
import { t } from "../i18n/t";
import { previewParts } from "./preview";
import "./ask.css";

/** Reserved answer: the agent proposes instead of asking (READINESS-003). */
const SKIP = "__skip__";

export type AskApi = Pick<typeof client, "answerQuestion">;

/** The question of a running `ask_user` step (its input is the contract), or null. */
function waitingQuestion(run: RunView): { stepId: string; question: string; options: string[]; preview: Part[] } | null {
  const step = run.status === "running" ? run.steps.find((s) => s.name === "ask_user" && s.status === "running") : undefined;
  const { question, options, preview } = step?.input ?? {};
  if (typeof question !== "string") return null;
  return { stepId: step!.id, question, options: Array.isArray(options) ? options.filter((o): o is string => typeof o === "string") : [], preview: previewParts(preview) };
}

/** The ghost parts of the open question, for the viewport (empty when no question is open). */
export const previewOfRun = (run: RunView): Part[] => waitingQuestion(run)?.preview ?? [];

/** Blocking agent question (step `ask_user`): options and free text; stays until the step finishes. */
export function AskCard({ run, api }: { run: RunView; api: AskApi }) {
  const asked = waitingQuestion(run);
  // keyed by step: a second question in the same run starts with a fresh card
  return asked && <Question key={asked.stepId} runId={run.runId} asked={asked} api={api} />;
}

function Question({ runId, asked, api }: { runId: string; asked: { question: string; options: string[]; preview: Part[] }; api: AskApi }) {
  const [text, setText] = useState("");
  const [state, setState] = useState<"idle" | "pending" | "sent">("idle");
  const [alert, setAlert] = useState<string | null>(null);
  const titleId = useId();
  const send = async (answer: string) => {
    setState("pending");
    setAlert(null);
    try {
      await api.answerQuestion(runId, answer);
      setState("sent");
    } catch (error) {
      setAlert(error instanceof ApiError && error.status !== 0 ? error.message : t("ask.error"));
      setState("idle");
    }
  };
  const disabled = state !== "idle";
  const blank = text.trim() === "";

  return (
    <div role="group" aria-labelledby={titleId} className="ask">
      <p role="status" className="sr-only">
        {t("ask.announce")}
      </p>
      <p id={titleId} className="ask__question">
        {asked.question}
      </p>
      {asked.options.length > 0 && (
        <div className="ask__options">
          {asked.options.map((option) => (
            <button key={option} type="button" className="ask__btn" disabled={disabled} onClick={() => void send(option)}>
              {option}
            </button>
          ))}
        </div>
      )}
      {asked.preview.length > 0 && <p className="ask__muted">{t("ask.previewNote")}</p>}
      <div className="ask__free">
        <input type="text" aria-label={t("ask.freeText")} className="ask__input" value={text} disabled={disabled} onChange={(e) => setText(e.target.value)} />
        <button type="button" className="ask__btn" disabled={disabled || blank} onClick={() => void send(text.trim())}>
          {t("ask.send")}
        </button>
      </div>
      <button type="button" className="ask__btn" disabled={disabled} onClick={() => void send(SKIP)}>
        {t("ask.skip")}
      </button>
      {state === "sent" && <p className="ask__muted">{t("ask.sent")}</p>}
      {alert && (
        <p role="alert" className="ask__alert">
          {alert}
        </p>
      )}
    </div>
  );
}
