import { useCallback, useEffect, useState } from "react";
import * as api from "./api";
import Chat from "./components/Chat";
import Login from "./components/Login";
import Notifications from "./components/Notifications";
import type { Me, ThreadItem } from "./types";

export default function App() {
  const [user, setUser] = useState<Me | null>(null);
  const [checking, setChecking] = useState(!!api.getToken());
  const [threads, setThreads] = useState<ThreadItem[]>([]);
  const [active, setActive] = useState<string | null>(null);
  const [menu, setMenu] = useState(false);
  const [chatKey, setChatKey] = useState(0); // a new key remounts the chat: it is bumped only when the user picks a conversation or starts a new one

  const logout = useCallback(() => { api.signOut(); setUser(null); setThreads([]); setActive(null); setChatKey((k) => k + 1); }, []);
  const refreshThreads = useCallback(() => api.listThreads().then(setThreads).catch(() => {}), []);

  useEffect(() => {
    if (!api.getToken()) return;
    api.me().then(setUser).catch(() => {}).finally(() => setChecking(false));
  }, []);
  useEffect(() => { window.addEventListener("hr:unauthorized", logout); return () => window.removeEventListener("hr:unauthorized", logout); }, [logout]);
  useEffect(() => { if (user) refreshThreads(); }, [user, refreshThreads]);

  // A conversation is created on the first message, so empty ones never pile up in the list.
  const open = (id: string | null) => { setActive(id); setChatKey((k) => k + 1); setMenu(false); };

  if (checking) return <p className="center">Loading…</p>;
  if (!user) return <Login onSignedIn={setUser} />;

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
          {threads.every((t) => t.title === "New chat") && <p className="muted">No conversations yet.</p>}
        </nav>
      </aside>
      <div className="main">
        <header>
          <button className="icon menu" aria-label="Show conversations" onClick={() => setMenu((m) => !m)}>☰</button>
          <h1>HR Assistant</h1>
          <span className="who">{user.email} · {user.role.replace("_", " ")}</span>
          <Notifications />
          <button onClick={logout}>Sign out</button>
        </header>
        <Chat key={chatKey} threadId={active} onCreated={setActive} onActivity={refreshThreads} />
      </div>
    </div>
  );
}
