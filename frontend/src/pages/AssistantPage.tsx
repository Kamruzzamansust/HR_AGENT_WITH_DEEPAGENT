import { useCallback, useEffect, useState } from "react";
import * as api from "../api";
import Chat from "../components/Chat";
import type { ThreadItem } from "../types";
import EmptyState from "../components/ui/EmptyState";

/** The full-screen assistant: past conversations on the left, the chat on the right. */
export default function AssistantPage() {
  const [threads, setThreads] = useState<ThreadItem[]>([]);
  const [active, setActive] = useState<string | null>(null);
  const [menu, setMenu] = useState(false);
  const [chatKey, setChatKey] = useState(0); // a new key remounts the chat: bumped only when the user picks a conversation or starts a new one

  const refreshThreads = useCallback(() => api.listThreads().then(setThreads).catch(() => {}), []);
  useEffect(() => { refreshThreads(); }, [refreshThreads]);

  // A conversation is created on the first message, so empty ones never pile up in the list.
  const open = (id: string | null) => { setActive(id); setChatKey((k) => k + 1); setMenu(false); };

  return (
    <div className="shell">
      <aside className={menu ? "side open" : "side"} aria-label="Conversations">
        <button className="primary" onClick={() => open(null)}>New chat</button>
        <nav>
          {threads.filter((t) => t.title !== "New chat").map((t) => (
            <button key={t.thread_id} className={t.thread_id === active ? "thread current" : "thread"} onClick={() => open(t.thread_id)}>
              {t.title || "New chat"}
              <small>{new Date(t.created_at).toLocaleDateString()}</small>
            </button>
          ))}
          {threads.every((t) => t.title === "New chat") && <EmptyState title="No conversations yet." />}
        </nav>
      </aside>
      <div className="main">
        <div className="toolbar"><button className="icon menu" aria-label="Show conversations" onClick={() => setMenu((m) => !m)}>☰ Conversations</button></div>
        <Chat key={chatKey} threadId={active} onCreated={setActive} onActivity={refreshThreads} />
      </div>
    </div>
  );
}
