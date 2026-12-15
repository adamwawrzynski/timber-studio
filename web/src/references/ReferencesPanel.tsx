import { ArrowLeft, Link as LinkIcon, ShieldAlert, Trash2, Upload } from "lucide-react";
import { type FormEvent, useId, useRef, useState } from "react";
import { t } from "../i18n/t";
import type { Reference, UseFor } from "./types";
import "./references.css";

const USE_FOR: UseFor[] = ["style", "dimensions", "material", "other"];

export interface ReferenceActions {
  addUrl: (url: string, useFor: UseFor) => Promise<void>;
  upload: (file: File, useFor: UseFor) => Promise<void>;
  remove: (id: string) => Promise<void>;
}

function confidenceText(value: number): string {
  const level = value >= 0.75 ? "high" : value >= 0.4 ? "medium" : "low";
  return t("references.confidence", { pct: Math.round(value * 100), level: t(`references.confidence.${level}`) });
}

function ReferenceCard({ reference: r, imageUrl, onRemove, onScreenshot }: { reference: Reference; imageUrl: (id: string) => string; onRemove: () => void; onScreenshot: () => void }) {
  const factsId = useId();
  const interpretationId = useId();
  const source = r.url ?? r.filename ?? r.id;
  const problem = r.status !== "fetched";
  return (
    <li className="reference">
      <div className="reference__head">
        <span className="reference__id">{r.id}</span>
        <span className="reference__source">{source}</span>
        <span className="reference__tag">{t(`references.useFor.${r.use_for}`)}</span>
        <button type="button" className="references-panel__icon-button" aria-label={t("references.remove", { id: r.id })} onClick={onRemove}>
          <Trash2 aria-hidden="true" size={18} />
        </button>
      </div>
      <span className="reference__badge">
        <ShieldAlert aria-hidden="true" size={14} />
        <span>{t(r.kind === "url" ? "references.untrusted" : "references.untrustedImage")}</span>
      </span>
      {r.kind === "image" && !problem && <img className="reference__image" src={imageUrl(r.id)} alt={t("references.imageAlt", { name: r.filename ?? r.id })} />}
      {problem && (
        <div className="reference__problem" role="status">
          <p className="reference__reason">
            <strong>{t(r.status === "blocked" ? "references.blocked" : "references.failed")}: </strong>
            {r.blocked_reason}
          </p>
          <button type="button" className="references-panel__button" onClick={onScreenshot}>
            <Upload aria-hidden="true" size={16} /> {t("references.screenshot")}
          </button>
        </div>
      )}
      {!problem && (
        <>
          <section aria-labelledby={factsId} className="reference__section">
            <h4 id={factsId}>{t("references.facts")}</h4>
            <p className="reference__hint">{t("references.factsHint")}</p>
            <dl className="reference__facts">
              {r.facts.map((f) => (
                <div key={f.label}>
                  <dt>{f.label}</dt>
                  <dd>{f.value}</dd>
                </div>
              ))}
            </dl>
          </section>
          <section aria-labelledby={interpretationId} className="reference__section">
            <h4 id={interpretationId}>{t("references.interpretation")}</h4>
            {r.interpretation ? (
              <>
                <p>{r.interpretation.text}</p>
                <p className="reference__confidence">{confidenceText(r.interpretation.confidence)}</p>
              </>
            ) : (
              <p className="reference__hint">{t("references.interpretationNone")}</p>
            )}
          </section>
        </>
      )}
    </li>
  );
}

/** Replaces the chat. Facts (from the source) and the agent's interpretation are always separate sections. */
export function ReferencesPanel({
  references,
  actions,
  imageUrl,
  onBack,
  opener,
  error,
  busy,
}: {
  references: Reference[];
  actions: ReferenceActions;
  imageUrl: (id: string) => string;
  onBack: () => void;
  opener: HTMLElement | null;
  error: string | null;
  busy: boolean;
}) {
  const [url, setUrl] = useState("");
  const [useFor, setUseFor] = useState<UseFor>("other");
  const file = useRef<HTMLInputElement>(null);
  const linkId = useId();
  const useForId = useId();
  const fileId = useId();

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!url.trim()) return;
    void actions.addUrl(url.trim(), useFor).then(() => setUrl(""));
  };

  return (
    <section className="references-panel" aria-label={t("references.title")}>
      <div className="references-panel__header">
        <button
          type="button"
          className="references-panel__button"
          onClick={() => {
            onBack();
            opener?.focus();
          }}
        >
          <ArrowLeft aria-hidden="true" size={16} /> {t("references.back")}
        </button>
        <h2>{t("references.title")}</h2>
      </div>
      <div className="references-panel__body">
        <form className="references-panel__add" onSubmit={submit} aria-label={t("references.add.title")}>
          <label htmlFor={linkId}>{t("references.add.link")}</label>
          <input id={linkId} type="url" inputMode="url" value={url} placeholder={t("references.add.linkPlaceholder")} onChange={(e) => setUrl(e.target.value)} />
          <label htmlFor={useForId}>{t("references.add.useFor")}</label>
          <select id={useForId} value={useFor} onChange={(e) => setUseFor(e.target.value as UseFor)}>
            {USE_FOR.map((u) => (
              <option key={u} value={u}>
                {t(`references.useFor.${u}`)}
              </option>
            ))}
          </select>
          <div className="references-panel__row">
            <button type="submit" className="references-panel__button references-panel__button--primary" disabled={busy}>
              <LinkIcon aria-hidden="true" size={16} /> {t("references.add.submit")}
            </button>
            <button type="button" className="references-panel__button" disabled={busy} onClick={() => file.current?.click()}>
              <Upload aria-hidden="true" size={16} /> {t("references.add.upload")}
            </button>
          </div>
          <label htmlFor={fileId} className="references-panel__sr">
            {t("references.add.image")}
          </label>
          <input
            id={fileId}
            ref={file}
            className="references-panel__sr"
            type="file"
            accept="image/png,image/jpeg,image/webp"
            tabIndex={-1}
            onChange={(e) => {
              const picked = e.target.files?.[0];
              e.target.value = "";
              if (picked) void actions.upload(picked, useFor);
            }}
          />
        </form>
        {error && (
          <p className="references-panel__error" role="alert">
            {error}
          </p>
        )}
        {references.length === 0 ? (
          <p className="reference__hint">{t("references.empty")}</p>
        ) : (
          <ul className="references-panel__list">
            {references.map((r) => (
              <ReferenceCard key={r.id} reference={r} imageUrl={imageUrl} onRemove={() => void actions.remove(r.id)} onScreenshot={() => file.current?.click()} />
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
