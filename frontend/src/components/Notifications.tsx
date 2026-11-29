import { useEffect, useState } from "react";
import * as api from "../api";
import type { Notice } from "../types";

export default function Notifications() {
  const [items, setItems] = useState<Notice[]>([]);
  const [open, setOpen] = useState(false);
  const load = () => api.notices().then(setItems).catch(() => {});

  useEffect(() => { load(); const t = setInterval(load, 30_000); return () => clearInterval(t); }, []);

  const unread = items.filter((n) => !n.read).length;
  const toggle = () => {
    setOpen((o) => !o);
    if (!open && unread) api.markAllRead().then(load).catch(() => {});
  };

  return (
    <div className="bell">
      <button className="icon" aria-label={`Notifications, ${unread} unread`} aria-expanded={open} onClick={toggle}>
        🔔{unread > 0 && <span className="badge">{unread}</span>}
      </button>
      {open && (
        <ul className="panel" aria-label="Notifications">
          {items.length === 0 && <li className="muted">Nothing new.</li>}
          {items.map((n) => (
            <li key={n.id} className={n.read ? "" : "unread"}>
              <strong>{n.title}</strong>
              <span>{n.body}</span>
              <small>{new Date(n.created_at).toLocaleString()}</small>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
