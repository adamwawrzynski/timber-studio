import { ArrowUp, Square, X } from "lucide-react";
import { type KeyboardEvent, type ReactNode, useEffect, useRef, useState } from "react";
import { t } from "../../i18n/t";
import type { ComposerProps } from "./Chat";

export function Composer({ onSend, onStop, sending, running, alert, chip, draft, placeholder }: ComposerProps) {
  const [text, setText] = useState("");
  const input = useRef<HTMLTextAreaElement>(null);
  const [seenDraft, setSeenDraft] = useState(draft);
  if (draft !== seenDraft) {
    setSeenDraft(draft); // a new draft object replaces the text once
    if (draft) setText(draft.text);
  }
  useEffect(() => {
    if (draft) input.current?.focus();
  }, [draft]);
  const [stopping, setStopping] = useState(false);
  if (!running && stopping) setStopping(false); // the run ended: forget the request
  const [pending, setPending] = useState(false);
  const inFlight = useRef(false); // guards a second submit before React re-renders
  const busy = pending || sending;
  const canSend = text.trim() !== "" && !busy && !running;

  async function submit() {
    if (!canSend || inFlight.current) return;
    inFlight.current = true;
    setPending(true);
    try {
      if (await onSend(text.trim())) setText("");
    } finally {
      inFlight.current = false;
      setPending(false);
    }
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      void submit();
    }
  }

  const sendLabel: ReactNode = running ? t("run.working") : t("composer.send");
  return (
    <form className="composer" onSubmit={(e) => { e.preventDefault(); void submit(); }}>
      {alert && (
        <p role="alert" className="composer__alert">
          {alert}
        </p>
      )}
      {chip && (
        <span className="composer__chip">
          {chip.label}
          <button type="button" aria-label={t("composer.chip.remove")} onClick={chip.onRemove}>
            <X size={14} aria-hidden={true} />
          </button>
        </span>
      )}
      <textarea
        ref={input}
        className="composer__input"
        aria-label={t("composer.label")}
        placeholder={placeholder ?? t("composer.placeholder")}
        value={text}
        readOnly={busy}
        rows={2}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={onKeyDown}
      />
      <p role="status" className="composer__status">
        {stopping && running ? t("composer.stopping") : ""}
      </p>
      <div className="composer__actions">
        {running && (
          <button
            type="button"
            className="composer__stop"
            onClick={() => {
              setStopping(true);
              onStop();
            }}
          >
            <Square size={16} aria-hidden={true} />
            {t("composer.stop")}
          </button>
        )}
        <button type="submit" className="composer__send" disabled={!canSend}>
          <ArrowUp size={16} aria-hidden={true} />
          {sendLabel}
        </button>
      </div>
    </form>
  );
}
