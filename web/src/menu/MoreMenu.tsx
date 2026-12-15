import { Ellipsis } from "lucide-react";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { t } from "../i18n/t";
import "./menu.css";

/** Items are data so views built elsewhere (Trace, Inspector, Compare) join the menu by supplying a handler. */
export interface MenuItem {
  id: string;
  label: string;
  onSelect: () => void;
}

/** The top-bar `⋯` menu (menu button pattern). Renders nothing without items: unavailable entries are hidden, never disabled. */
export function MoreMenu({ items }: { items: MenuItem[] }) {
  const [open, setOpen] = useState(false);
  const wrapper = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const menu = useRef<HTMLDivElement>(null);
  const entries = () => [...(menu.current?.querySelectorAll<HTMLElement>('[role="menuitem"]') ?? [])];

  useEffect(() => {
    if (open) entries()[0]?.focus();
  }, [open]);

  useEffect(() => {
    if (!open) return;
    // Capture phase: Esc closes the menu and does not also clear the part selection (WEB-FRONTEND-062, 070).
    const esc = (e: globalThis.KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.stopPropagation();
      setOpen(false);
      button.current?.focus();
    };
    const away = (e: PointerEvent) => {
      if (!wrapper.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("keydown", esc, true);
    document.addEventListener("pointerdown", away);
    return () => {
      document.removeEventListener("keydown", esc, true);
      document.removeEventListener("pointerdown", away);
    };
  }, [open]);

  if (items.length === 0) return null;

  const onButtonKey = (e: KeyboardEvent) => {
    if (e.key !== "ArrowDown") return; // Enter and Space already click the button
    e.preventDefault();
    setOpen(true);
  };
  const onMenuKey = (e: KeyboardEvent) => {
    if (e.key === "Tab") return setOpen(false);
    const all = entries();
    const at = all.indexOf(document.activeElement as HTMLElement);
    const to = { ArrowDown: (at + 1) % all.length, ArrowUp: (at - 1 + all.length) % all.length, Home: 0, End: all.length - 1 }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    all[to]?.focus();
  };

  return (
    <div className="more-menu" ref={wrapper}>
      <button
        ref={button}
        type="button"
        className="more-menu__button"
        aria-label={t("menu.more")}
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        onKeyDown={onButtonKey}
      >
        <Ellipsis aria-hidden="true" size={20} strokeWidth={1.75} />
      </button>
      {open && (
        <div ref={menu} role="menu" aria-label={t("menu.more")} tabIndex={-1} className="more-menu__popover" onKeyDown={onMenuKey}>
          {items.map((it) => (
            <button
              key={it.id}
              type="button"
              role="menuitem"
              className="more-menu__item"
              onClick={() => {
                setOpen(false);
                button.current?.focus();
                it.onSelect();
              }}
            >
              {it.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
