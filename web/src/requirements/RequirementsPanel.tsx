import { ArrowLeft, Check, CircleDot, FileText, Flag, Lightbulb, Link2, Pencil, Trash2, User } from "lucide-react";
import { useState, type KeyboardEvent } from "react";
import { t } from "../i18n/t";
import type { Priority, ReqStatus, Requirement, Source } from "./types";
import "./requirements.css";

export interface RequirementActions {
  confirm: (id: string) => void | Promise<unknown>;
  remove: (id: string) => void | Promise<unknown>;
  edit: (id: string, text: string) => void | Promise<unknown>;
}

const PRIORITY_ICON: Record<Priority, typeof Flag> = { must: Flag, should: Flag, could: Flag };
const SOURCE_ICON: Record<Source, typeof User> = { user: User, inferred: Lightbulb, reference: Link2 };
const STATUS_ICON: Record<ReqStatus, typeof Check> = { confirmed: Check, proposed: CircleDot };

function Attr({ kind, value, Icon }: { kind: "priority" | "source" | "status"; value: string; Icon: typeof Flag }) {
  return (
    <span className={`req-attr req-attr--${kind}-${value}`} title={t(`req.${kind}.label`)}>
      <Icon aria-hidden="true" size={14} strokeWidth={1.75} />
      {t(`req.${kind}.${value}`)}
    </span>
  );
}

function Row({ r, actions }: { r: Requirement; actions: RequirementActions }) {
  const [draft, setDraft] = useState<string | null>(null);
  const save = () => {
    if (draft === null) return;
    const text = draft.trim();
    setDraft(null);
    if (text && text !== r.text) void actions.edit(r.id, text);
  };
  const onKey = (e: KeyboardEvent) => {
    if (e.key === "Enter") save();
    if (e.key === "Escape") {
      e.stopPropagation();
      setDraft(null);
    }
  };
  const PriorityIcon = PRIORITY_ICON[r.priority];
  return (
    <li className="req-row">
      <div className="req-row__head">
        <span className="req-row__id">{r.id}</span>
        <Attr kind="priority" value={r.priority} Icon={PriorityIcon} />
        <Attr kind="source" value={r.source} Icon={SOURCE_ICON[r.source]} />
        <Attr kind="status" value={r.status} Icon={STATUS_ICON[r.status]} />
      </div>
      {draft === null ? (
        <p className="req-row__text">{r.text}</p>
      ) : (
        <input className="req-row__input" aria-label={t("req.editField", { id: r.id })} value={draft} onChange={(e) => setDraft(e.target.value)} onKeyDown={onKey} ref={(el) => el?.focus()} />
      )}
      <div className="req-row__actions">
        {draft === null ? (
          <>
            {r.status === "proposed" && (
              <>
                <button type="button" className="req-btn req-btn--primary" aria-label={t("req.confirmAria", { id: r.id })} onClick={() => void actions.confirm(r.id)}>
                  <Check aria-hidden="true" size={16} />
                  {t("req.confirm")}
                </button>
                <button type="button" className="req-btn" aria-label={t("req.removeAria", { id: r.id })} onClick={() => void actions.remove(r.id)}>
                  <Trash2 aria-hidden="true" size={16} />
                  {t("req.remove")}
                </button>
              </>
            )}
            <button type="button" className="req-btn" aria-label={t("req.editAria", { id: r.id })} onClick={() => setDraft(r.text)}>
              <Pencil aria-hidden="true" size={16} />
              {t("req.edit")}
            </button>
          </>
        ) : (
          <>
            <button type="button" className="req-btn req-btn--primary" onClick={save}>
              {t("req.save")}
            </button>
            <button type="button" className="req-btn" onClick={() => setDraft(null)}>
              {t("req.cancel")}
            </button>
          </>
        )}
      </div>
    </li>
  );
}

/** Replaces the chat (screen 22); the viewport stays live. */
export function RequirementsPanel({
  requirements,
  actions,
  onBack,
  opener,
}: {
  requirements: Requirement[];
  actions: RequirementActions;
  onBack: () => void;
  /** The control that opened the panel; it gets focus back. */
  opener?: HTMLElement | null;
}) {
  return (
    <section className="req-panel" aria-labelledby="req-title">
      <header className="req-panel__header">
        <button
          type="button"
          className="req-btn"
          onClick={() => {
            onBack();
            opener?.focus();
          }}
        >
          <ArrowLeft aria-hidden="true" size={16} />
          {t("req.back")}
        </button>
        <h2 id="req-title" className="req-panel__title">
          {t("req.title")}
        </h2>
      </header>
      {requirements.length === 0 ? (
        <p className="req-panel__empty">
          <FileText aria-hidden="true" size={18} /> {t("req.empty")}
        </p>
      ) : (
        <ul className="req-list" aria-label={t("req.list")}>
          {requirements.map((r) => (
            <Row key={r.id} r={r} actions={actions} />
          ))}
        </ul>
      )}
    </section>
  );
}
