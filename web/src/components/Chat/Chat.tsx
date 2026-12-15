import { type ReactNode, useEffect } from "react";
import type { RunView, StepView } from "../../api/types";
import { t } from "../../i18n/t";
import { Composer } from "./Composer";
import { RunCard } from "./RunCard";
import type { RunFeed, TranscriptItem, UseRunFeed } from "./types";
import { UserMessage } from "./UserMessage";
import { Welcome } from "./Welcome";
import "./Chat.css";

export interface ComposerProps {
  onSend: (text: string) => Promise<boolean>;
  onStop: () => void;
  sending: boolean;
  running: boolean;
  alert: string | null;
  /** Context chip (selected part); the app owns the selection. */
  chip?: { label: string; onRemove: () => void } | null;
  /** Replaces the input text and focuses it; each new object applies once (the app sets it for "Ask about this"). */
  draft?: { text: string } | null;
  /** Overrides the default placeholder (the app sets it while the chat is empty). */
  placeholder?: string;
}

export interface RelatedProps {
  requirements: number;
  references: number;
  onOpenRequirements: () => void;
  onOpenReferences: () => void;
}

export interface ChatProps {
  /** Shared project memory strip; rendered only when the app supplies it (Phase 5 panels). */
  related?: RelatedProps;
  /** "View trace" in the run card footer; hidden until the app supplies it (Phase 4). */
  onViewTrace?: (runId: string) => void;
  transcript: TranscriptItem[];
  useRunFeed: UseRunFeed;
  /** Called whenever a run's live view changes (the project state uses it for revisions and the active-run lock). */
  onReportRun: (run: RunView) => void;
  onOpenStep: (run: RunView, step: StepView, trigger: HTMLElement) => void;
  composer: ComposerProps;
  /** Shown while the transcript is empty; the app passes it once the project is loaded. */
  onPickExample?: (text: string) => void;
  /** Per-run extras under a card (group D: reconnecting banner, connection lost, budget callouts). */
  renderRunStatus?: (feed: RunFeed) => ReactNode;
  /** Chat-level callouts (group D: no key) rendered after the transcript, before the composer. */
  children?: ReactNode;
}

type RunItem = Extract<TranscriptItem, { kind: "run" }>;

function RunEntry({ item, useRunFeed, onReportRun, onOpenStep, renderRunStatus, onViewTrace }: { item: RunItem } & Pick<ChatProps, "useRunFeed" | "onReportRun" | "onOpenStep" | "renderRunStatus" | "onViewTrace">) {
  const feed = useRunFeed({ runId: item.runId, initialEvents: item.initialEvents, follow: item.follow });
  useEffect(() => onReportRun(feed.run), [feed.run, onReportRun]);
  return (
    <>
      <RunCard run={feed.run} number={item.number} onOpenStep={(step, trigger) => onOpenStep(feed.run, step, trigger)} onViewTrace={onViewTrace} />
      {renderRunStatus?.(feed)}
    </>
  );
}

export function Chat({ transcript, useRunFeed, onReportRun, onOpenStep, composer, onPickExample, renderRunStatus, children, related, onViewTrace }: ChatProps) {
  return (
    <section className="chat" aria-label={t("chat.title")}>
      <div className="chat__header">
        <h2 className="chat__title">{t("chat.title")}</h2>
        <span className="chat__mode">{t("chat.mode")}</span>
      </div>
      {related && (
        <div className="chat__related">
          <button type="button" onClick={related.onOpenRequirements}>
            {t(related.requirements === 1 ? "related.requirements.one" : "related.requirements", { n: related.requirements })}
          </button>
          <button type="button" onClick={related.onOpenReferences}>
            {t(related.references === 1 ? "related.references.one" : "related.references", { n: related.references })}
          </button>
        </div>
      )}
      <div className="chat__transcript">
        <ol className="chat__items" aria-label={t("chat.transcript")}>
          {transcript.map((item) =>
            item.kind === "user" ? (
              <li key={item.message.id}>
                <UserMessage text={item.message.text} />
              </li>
            ) : (
              <li key={item.runId}>
                <RunEntry item={item} useRunFeed={useRunFeed} onReportRun={onReportRun} onOpenStep={onOpenStep} renderRunStatus={renderRunStatus} onViewTrace={onViewTrace} />
              </li>
            ),
          )}
        </ol>
        {onPickExample && transcript.length === 0 && <Welcome onPick={onPickExample} />}
        {children}
      </div>
      <Composer {...composer} />
    </section>
  );
}
