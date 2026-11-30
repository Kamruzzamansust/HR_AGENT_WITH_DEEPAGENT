import { lazy, Suspense, useEffect, useRef, useState } from "react";
import * as api from "../api";
import { toChatMessages } from "../history";
import { actionRequests } from "../sse";
import type { ActionRequest, ChatMessage, StreamEvent } from "../types";
import ConfirmCard from "./ConfirmCard";
import Markdown from "./Markdown";

const Voice = lazy(() => import("./Voice")); // the LiveKit library is only downloaded when someone opens the voice panel

const friendly = (e: unknown) =>
  e instanceof api.ApiError && e.status === 429 ? `You are sending messages too fast. Try again in ${e.retryAfter ?? 60} seconds.`
  : e instanceof api.ApiError && e.status === 404 ? "This conversation is no longer available."
  : "Something went wrong. Please try again.";

interface Props { threadId: string | null; onCreated: (id: string) => void; onActivity: () => void }

export default function Chat({ threadId, onCreated, onActivity }: Props) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [working, setWorking] = useState(false);
  const [confirm, setConfirm] = useState<ActionRequest[] | null>(null);
  const [error, setError] = useState("");
  const [voice, setVoice] = useState(false);
  const id = useRef<string | null>(threadId); // set when the conversation is created on the first message
  const abort = useRef<AbortController | null>(null);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!threadId) return;
    let live = true;
    api.threadState(threadId).then((s) => {
      if (!live) return;
      setMessages(toChatMessages(s.messages));
      if (s.pending_confirmation) setConfirm([]); // the details are not stored with the thread: only a safe "reject" is offered
    }).catch((e) => live && setError(friendly(e)));
    return () => { live = false; abort.current?.abort(); };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps -- the parent remounts this component (new key) to switch conversation
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [messages, confirm, working]);

  const onEvent = (e: StreamEvent) => {
    if (e.event === "token") setMessages((m) => { const last = m[m.length - 1]; return [...m.slice(0, -1), { ...last, content: last.content + e.data.text }]; });
    else if (e.event === "status") setWorking(true); // the stream names a graph node, not a specialist, so no name is shown
    else if (e.event === "confirm_required") setConfirm(actionRequests(e.data.interrupts));
    else if (e.event === "error") setError(e.data.message);
  };

  const run = async (go: (signal: AbortSignal) => Promise<void>) => {
    setBusy(true); setError(""); setWorking(false);
    abort.current = new AbortController();
    setMessages((m) => [...m, { role: "assistant", content: "" }]);
    try { await go(abort.current.signal); }
    catch (e) { if ((e as Error).name !== "AbortError") setError(friendly(e)); }
    finally {
      setBusy(false); setWorking(false);
      setMessages((m) => (m[m.length - 1]?.content === "" ? m.slice(0, -1) : m)); // drop an empty reply (the assistant only asked for a confirmation)
      onActivity();
    }
  };

  const send = (e: React.FormEvent) => {
    e.preventDefault();
    const text = draft.trim();
    if (!text || busy || confirm) return;
    setDraft("");
    setMessages((m) => [...m, { role: "user", content: text }]);
    run(async (s) => {
      if (!id.current) { id.current = (await api.createThread()).thread_id; onCreated(id.current); }
      await api.sendMessage(id.current, text, onEvent, s);
    });
  };

  const decide = (approve: boolean) => {
    const count = Math.max(confirm?.length ?? 1, 1);
    setConfirm(null);
    run((s) => api.resume(id.current!, Array.from({ length: count }, () => (approve ? { type: "approve" } : { type: "reject" })), onEvent, s));
  };

  return (
    <section className="chat">
      <div className="log" role="log" aria-live="polite" aria-label="Conversation">
        {messages.length === 0 && !confirm && (
          <div className="empty">
            <h2>How can I help?</h2>
            <p className="muted">Ask about policies, your leave or attendance, or HR tasks you are allowed to do. Nothing is submitted without your confirmation. Each conversation is separate: the assistant does not see your other conversations.</p>
          </div>
        )}
        {messages.map((m, i) => (
          <article key={i} className={`msg ${m.role}`}>
            {m.role === "assistant" ? <Markdown text={m.content} /> : <p>{m.content}</p>}
          </article>
        ))}
        {working && <p className="muted working">Working on it…</p>}
        {confirm && <ConfirmCard actions={confirm} busy={busy} onDecide={decide} />}
        {error && <p role="alert" className="error">{error}</p>}
        <div ref={end} />
      </div>
      {voice && <Suspense fallback={<p className="muted voice">Loading voice…</p>}><Voice onClose={() => setVoice(false)} /></Suspense>}
      <form className="composer" onSubmit={send}>
        <textarea
          value={draft} rows={2} maxLength={4000} disabled={!!confirm}
          placeholder={confirm ? "Confirm or reject above to continue" : "Ask the HR assistant…"}
          aria-label="Message"
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); e.currentTarget.form?.requestSubmit(); } }}
        />
        {!voice && <button type="button" onClick={() => setVoice(true)} aria-label="Talk to the assistant by voice">Talk</button>}
        {busy ? <button type="button" onClick={() => abort.current?.abort()}>Stop</button> : <button className="primary" disabled={!draft.trim() || !!confirm}>Send</button>}
      </form>
      <p className="notice">Do not paste card numbers, passwords or other secrets. Answers can be wrong: check important facts with HR.</p>
    </section>
  );
}
