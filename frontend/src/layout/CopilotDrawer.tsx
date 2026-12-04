import { useQueryClient } from "@tanstack/react-query";
import { lazy, Suspense, useEffect, useState } from "react";

const Chat = lazy(() => import("../components/Chat")); // the chat (and voice) code loads when the drawer first opens

/** The assistant beside any page. It stays mounted while hidden, so closing and reopening keeps the conversation. */
export default function CopilotDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  const queries = useQueryClient();
  const [threadId, setThreadId] = useState<string | null>(null);
  const [key, setKey] = useState(0);

  useEffect(() => {
    if (!open) return;
    const esc = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [open, onClose]);

  const changed = () => queries.invalidateQueries(); // the assistant may have submitted a leave request or a ticket: refresh what the pages show

  return (
    <aside className="drawer" aria-label="Assistant" hidden={!open}>
      <div className="drawer-bar">
        <strong>Assistant</strong>
        <button onClick={() => { setThreadId(null); setKey((k) => k + 1); }}>New chat</button>
        <button className="icon" aria-label="Close the assistant" onClick={onClose}>✕</button>
      </div>
      <Suspense fallback={<p className="muted">Loading…</p>}><Chat key={key} threadId={threadId} onCreated={setThreadId} onActivity={changed} /></Suspense>
    </aside>
  );
}
