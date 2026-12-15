import { Download } from "lucide-react";
import { useState } from "react";
import type { VerificationAnswer } from "../api/types";
import { t } from "../i18n/t";
import { modelUrl } from "../viewport/modelCache";
import "./menu.css";

const saveBlob = (blob: Blob, name: string) => {
  const url = URL.createObjectURL(blob);
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  a.click();
  URL.revokeObjectURL(url);
};

/** Downloads the current revision's GLB; only a fresh PASS report gives a plain name, anything else is a "concept". */
export function ExportButton({
  projectId,
  projectName,
  revisionNumber,
  verification,
  fetchFn = (url) => fetch(url),
  save = saveBlob,
}: {
  projectId: string;
  projectName: string;
  revisionNumber: number;
  verification: VerificationAnswer | null | undefined;
  fetchFn?: (url: string) => Promise<Response>;
  save?: (blob: Blob, name: string) => void;
}) {
  const [failed, setFailed] = useState(false);
  const report = verification?.report;
  const verified = !!report && !verification.stale && !report.stale && report.verdict === "PASS";
  const name = `${projectName.replace(/[\\/:*?"<>|]/g, "-")}-rev-${String(revisionNumber).padStart(2, "0")}${verified ? "" : "-concept"}.glb`;

  const run = async () => {
    setFailed(false);
    try {
      const response = await fetchFn(modelUrl(projectId, revisionNumber));
      if (!response.ok) return setFailed(true);
      save(await response.blob(), name);
    } catch {
      setFailed(true);
    }
  };

  return (
    <span className="export">
      <button type="button" className="export__button" onClick={() => void run()}>
        <Download aria-hidden="true" size={18} strokeWidth={1.75} />
        {t("export.button")}
      </button>
      {!verified && <span className="export__note">{t("export.concept")}</span>}
      {failed && (
        <span role="alert" className="export__error">
          {t("export.error")}
        </span>
      )}
    </span>
  );
}
