import { List } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import { t } from "../i18n/t";
import { PartsPanel, type PartsPanelProps } from "./PartsPanel";
import "./parts.css";

/** The "Parts" button over the viewport and the panel it toggles (never a permanent panel). */
export function PartsLayer(props: Omit<PartsPanelProps, "onClose">) {
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const id = useId();

  useEffect(() => {
    if (!open) return;
    // Capture phase, so this Escape closes the panel and does not also clear the part selection.
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.stopPropagation();
      setOpen(false);
      button.current?.focus();
    };
    document.addEventListener("keydown", onKey, true);
    return () => document.removeEventListener("keydown", onKey, true);
  }, [open]);

  return (
    <>
      <button type="button" ref={button} className="parts-toggle" aria-expanded={open} aria-controls={id} onClick={() => setOpen((o) => !o)}>
        <List size={18} aria-hidden={true} />
        {t("parts.toggle")}
      </button>
      {open && (
        <div id={id}>
          <PartsPanel {...props} onClose={() => setOpen(false)} />
        </div>
      )}
    </>
  );
}
