import type { RevisionDiff, RevisionVerification } from "../api/types";
import { t } from "../i18n/t";
import { VerdictPill } from "../verification/VerdictPill";

/** Counts, ids (modified with their changed fields), B's verdict and the preserved-requirements count, all as text. */
export function WhatChanged({ diff, verification }: { diff: RevisionDiff; verification: RevisionVerification | null }) {
  const groups = [
    { key: "added", items: diff.added },
    { key: "removed", items: diff.removed },
    { key: "modified", items: diff.modified.map((m) => `${m.part_id} (${m.fields.join(", ")})`) },
  ] as const;
  return (
    <section className="history__card" aria-labelledby="history-card-title">
      <h3 id="history-card-title">{t("history.changed")}</h3>
      <ul className="history__diff">
        {groups.map(({ key, items }) => (
          <li key={key}>
            <span className={`history__swatch history__swatch--${key}`} aria-hidden="true" />
            <strong>{t(`revisions.diff.${key}`, { n: items.length })}</strong>
            <ul className="history__ids">
              {items.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
      {verification && <VerdictPill verdict={verification.report === null ? "none" : verification.report.verdict} />}
      {diff.requirements_preserved !== null && <p>{t("history.preserved", { n: diff.requirements_preserved })}</p>}
    </section>
  );
}
