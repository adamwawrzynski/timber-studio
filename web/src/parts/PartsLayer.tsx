import { useEffect, useId, useRef } from "react";
import { PartsPanel, type PartsPanelProps } from "./PartsPanel";
import "./parts.css";

/** The parts panel; opened by the viewport's "Parts list" button (never a permanent panel), so `open` is controlled. */
export function PartsLayer({ open, onClose, ...props }: PartsPanelProps & { open: boolean }) {
  const opener = useRef<Element | null>(null);
  const id = useId();

  useEffect(() => {
    if (!open) return;
    opener.current = document.activeElement;
    // Capture phase, so this Escape closes the panel and does not also clear the part selection.
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.stopPropagation();
      onClose();
      (opener.current as HTMLElement | null)?.focus?.();
    };
    document.addEventListener("keydown", onKey, true);
    return () => document.removeEventListener("keydown", onKey, true);
  }, [open, onClose]);

  return open ? (
    <div id={id}>
      <PartsPanel {...props} onClose={onClose} />
    </div>
  ) : null;
}
