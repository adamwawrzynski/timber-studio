import { ChevronDown, Plus } from "lucide-react";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import type { ProjectSummary } from "../api/types";
import { t } from "../i18n/t";
import { relativeTime } from "./Chat/format";
import "./ProjectMenu.css";

type Row = Pick<ProjectSummary, "id" | "name"> & Partial<ProjectSummary>;

const messageCount = (n: number) => t(n === 0 ? "menu.messages.zero" : n === 1 ? "menu.messages.one" : "menu.messages.other", { n });

/** The project name as a menu button: "New project" first, then the existing projects, newest activity first. */
export function ProjectMenu({
  currentId,
  currentName,
  onList,
  onOpen,
  onNew,
}: {
  currentId: string;
  currentName: string;
  onList: () => Promise<ProjectSummary[]>;
  onOpen: (id: string) => void;
  onNew: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [list, setList] = useState<ProjectSummary[] | null>(null);
  const wrapper = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const menu = useRef<HTMLDivElement>(null);
  const requests = useRef(0);

  const entries = () => [...(menu.current?.querySelectorAll<HTMLElement>('[role="menuitem"]') ?? [])];

  const show = () => {
    const mine = ++requests.current;
    setOpen(true);
    onList().then(
      (rows) => mine === requests.current && setList(rows),
      () => mine === requests.current && setList([]), // keep working with the current project only
    );
  };
  const close = (restoreFocus: boolean) => {
    requests.current++;
    setOpen(false);
    setList(null);
    if (restoreFocus) button.current?.focus();
  };

  useEffect(() => {
    if (open) entries()[0]?.focus();
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const away = (e: PointerEvent) => {
      if (!wrapper.current?.contains(e.target as Node)) {
        requests.current++;
        setOpen(false);
        setList(null);
      }
    };
    document.addEventListener("pointerdown", away);
    return () => document.removeEventListener("pointerdown", away);
  }, [open]);

  const onKeyDown = (e: KeyboardEvent) => {
    if (e.key === "Escape") {
      e.stopPropagation();
      close(true);
      return;
    }
    const all = entries();
    const at = all.indexOf(document.activeElement as HTMLElement);
    const to = { ArrowDown: (at + 1) % all.length, ArrowUp: (at - 1 + all.length) % all.length, Home: 0, End: all.length - 1 }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    all[to]?.focus();
  };

  const rows: Row[] = list ?? [];
  const shown: Row[] = rows.some((r) => r.id === currentId) ? rows : [{ id: currentId, name: currentName }, ...rows];

  return (
    <div className="project-menu" ref={wrapper}>
      <button
        ref={button}
        type="button"
        className="project-menu__button"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => (open ? close(false) : show())}
      >
        <span className="project-menu__name">{currentName}</span>
        <ChevronDown aria-hidden="true" size={16} strokeWidth={1.75} />
      </button>
      {open && (
        <div
          ref={menu}
          role="menu"
          aria-label={t("menu.projects")}
          tabIndex={-1}
          className="project-menu__popover"
          onKeyDown={onKeyDown}
          onBlur={(e) => {
            if (!wrapper.current?.contains(e.relatedTarget as Node | null)) close(false); // focus left the menu
          }}
        >
          <button
            type="button"
            role="menuitem"
            className="project-menu__item project-menu__item--new"
            onClick={() => {
              close(true);
              onNew();
            }}
          >
            <Plus aria-hidden="true" size={16} strokeWidth={1.75} />
            {t("menu.new")}
          </button>
          {shown.map((row) => (
            <button
              key={row.id}
              type="button"
              role="menuitem"
              className="project-menu__item"
              aria-current={row.id === currentId ? "true" : undefined}
              onClick={() => {
                close(true);
                onOpen(row.id);
              }}
            >
              <span className="project-menu__title">{row.name}</span>
              {row.updated_at !== undefined && row.message_count !== undefined && (
                <span className="project-menu__meta">
                  {relativeTime(row.updated_at)} · {messageCount(row.message_count)}
                </span>
              )}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
