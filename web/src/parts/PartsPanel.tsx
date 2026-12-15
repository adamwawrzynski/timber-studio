import { Eye, EyeOff, Lock, LockOpen, X } from "lucide-react";
import { useRef, useState } from "react";
import { ApiError } from "../api/client";
import type { Part, VerificationAnswer } from "../api/types";
import { t } from "../i18n/t";
import { CheckStatusBadge } from "../verification/VerdictPill";
import "./parts.css";

export interface PartsPanelProps {
  parts: Part[];
  selectedId: string | null;
  hiddenIds: ReadonlySet<string>;
  verification: VerificationAnswer | null;
  onSelect: (id: string) => void;
  onToggleHidden: (id: string) => void;
  /** Rejects when the backend refuses; the panel shows the failure. */
  onToggleLock: (id: string, locked: boolean) => Promise<void>;
  onClose: () => void;
}

/** Accessible equivalent of the 3D scene: one row per part, one tab stop, arrow keys move and select. */
export function PartsPanel({ parts, selectedId, hiddenIds, verification, onSelect, onToggleHidden, onToggleLock, onClose }: PartsPanelProps) {
  const [focused, setFocused] = useState<string | null>(null);
  const [alert, setAlert] = useState<string | null>(null);
  const buttons = useRef(new Map<string, HTMLButtonElement>());
  // a stale report says nothing about the parts of this revision
  const report = verification && !verification.stale ? verification.report : null;
  const active = [focused, selectedId, parts[0]?.id].find((id) => id != null && parts.some((p) => p.id === id)) ?? null;

  const move = (to: number) => {
    const part = parts[Math.max(0, Math.min(parts.length - 1, to))];
    if (!part) return;
    setFocused(part.id);
    buttons.current.get(part.id)?.focus();
    onSelect(part.id);
  };
  const onKeyDown = (e: React.KeyboardEvent, index: number) => {
    const target = { ArrowDown: index + 1, ArrowUp: index - 1, Home: 0, End: parts.length - 1 }[e.key];
    if (target === undefined) return;
    e.preventDefault();
    move(target);
  };
  const toggleLock = async (part: Part) => {
    setAlert(null);
    try {
      await onToggleLock(part.id, !part.locked);
    } catch (error) {
      setAlert(error instanceof ApiError && error.status !== 0 ? error.message : t("parts.lockError"));
    }
  };

  return (
    <aside className="parts" aria-label={t("parts.title")}>
      <div className="parts__head">
        <h2 className="parts__title">{t("parts.title")}</h2>
        <button type="button" className="parts__icon" aria-label={t("parts.close")} onClick={onClose}>
          <X size={18} aria-hidden={true} />
        </button>
      </div>
      <ul className="parts__list" aria-label={t("parts.list")}>
        {parts.map((part, i) => {
          const issues = report?.checks.filter((c) => c.required && c.status === "FAIL" && c.part_ids.includes(part.id)) ?? [];
          const tab = part.id === active ? 0 : -1;
          const hidden = hiddenIds.has(part.id);
          return (
            <li key={part.id} className="parts__row" aria-current={part.id === selectedId ? "true" : undefined}>
              <button
                type="button"
                className="parts__select"
                tabIndex={tab}
                ref={(el) => void (el ? buttons.current.set(part.id, el) : buttons.current.delete(part.id))}
                onFocus={() => setFocused(part.id)}
                onClick={() => onSelect(part.id)}
                onKeyDown={(e) => onKeyDown(e, i)}
              >
                <strong>{part.name}</strong>
                <code>{part.id}</code>
                <span className="parts__meta">{part.kind}</span>
                <span className="parts__meta">{part.material}</span>
              </button>
              <div className="parts__status">
                {issues.length === 0 ? (
                  <span className="parts__meta">{t("parts.noIssues")}</span>
                ) : (
                  issues.map((c) => (
                    <span key={c.check_id} className="parts__issue">
                      <CheckStatusBadge status="FAIL" />
                      <code>{c.check_id}</code>
                    </span>
                  ))
                )}
              </div>
              <button type="button" className="parts__icon" tabIndex={tab} aria-pressed={hidden} aria-label={t("parts.hide", { name: part.name })} onClick={() => onToggleHidden(part.id)}>
                {hidden ? <EyeOff size={18} aria-hidden={true} /> : <Eye size={18} aria-hidden={true} />}
              </button>
              <button type="button" className="parts__icon" tabIndex={tab} aria-pressed={part.locked ?? false} aria-label={t("parts.lock", { name: part.name })} onClick={() => void toggleLock(part)}>
                {part.locked ? <Lock size={18} aria-hidden={true} /> : <LockOpen size={18} aria-hidden={true} />}
              </button>
            </li>
          );
        })}
      </ul>
      {alert && (
        <p role="alert" className="parts__alert">
          {alert}
        </p>
      )}
    </aside>
  );
}
