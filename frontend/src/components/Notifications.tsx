import { useEffect, useRef, useState } from "react";
import * as api from "../api";
import type { Notice } from "../types";

const when = (iso: string) => new Date(iso).toLocaleString("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

export default function Notifications() {
  const [items, setItems] = useState<Notice[]>([]);
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const load = () => api.notices().then(setItems).catch(() => {});

  useEffect(() => { load(); const t = setInterval(load, 30_000); return () => clearInterval(t); }, []);

  // Escape or a click elsewhere closes the panel; Escape puts focus back on the bell.
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") { setOpen(false); button.current?.focus(); } };
    const onClick = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onClick);
    return () => { document.removeEventListener("keydown", onKey); document.removeEventListener("mousedown", onClick); };
  }, [open]);

  const unread = items.filter((n) => !n.read).length;
  const toggle = () => {
    setOpen((o) => !o);
    if (!open && unread) api.markAllRead().then(load).catch(() => {});
  };

  return (
    <div className="bell" ref={box}>
      <button ref={button} className="icon-btn" aria-label={`Notifications, ${unread} unread`} aria-expanded={open} onClick={toggle}>
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M6 9a6 6 0 1 1 12 0c0 5 2 6.5 2 6.5H4S6 14 6 9" /><path d="M10 19a2 2 0 0 0 4 0" />
        </svg>
        {unread > 0 && <span className="badge" aria-hidden="true">{unread > 9 ? "9+" : unread}</span>}
      </button>
      {open && (
        <div className="panel" role="region" aria-label="Notifications">
          <p className="panel-title">Notifications</p>
          <ul>
            {items.length === 0 && <li className="muted">You have no notifications.</li>}
            {items.map((n) => (
              <li key={n.id} className={n.read ? "" : "unread"}>
                <strong>{n.title}</strong>
                <span>{n.body}</span>
                <small className="ui-num">{when(n.created_at)}</small>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
