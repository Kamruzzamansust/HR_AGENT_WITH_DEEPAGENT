import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Me, TicketView } from "../types";

const when = (iso: string | null) => (iso ? iso.replace("T", " ").slice(0, 16) : "—");

/** One ticket and its thread. The person who raised it sees HR's replies; HR also sees internal notes and handles the ticket. */
export default function TicketPage({ user }: { user: Me }) {
  const id = Number(useParams().id);
  const q = useQuery({ queryKey: ["tickets", "one", id], queryFn: () => api.ticket(id) });
  if (q.isPending) return <div className="page"><p className="muted">Loading…</p></div>;
  if (q.isError) return <div className="page"><p className="error">{errorText(q.error)}</p></div>;
  const t = q.data;
  const hr = t.employee_code !== null; // the server includes who raised it only for HR
  return (
    <div className="page">
      <p><Link to={hr ? "/helpdesk/queue" : "/helpdesk"}>← {hr ? "Help desk queue" : "Help desk"}</Link></p>
      <h2>#{t.ticket_id} {t.subject}</h2>
      <p className="muted">{[humanize(t.category), humanize(t.status), `${humanize(t.priority)} priority`, `opened ${when(t.opened)}`, t.due_at && `due ${when(t.due_at)}`,
        t.assignee && `handled by ${t.assignee}`, hr && `from ${t.employee_name} (${t.employee_code})`].filter(Boolean).join(" · ")}</p>
      {t.details && <p className="pre">{t.details}</p>}
      {hr && user.permissions.includes("ticket.manage") && <Handle t={t} />}
      <section>
        <h3>Replies</h3>
        {t.comments.length === 0 ? <p className="muted">No replies yet.</p> : (
          <ul className="stack">{t.comments.map((c) => (
            <li key={c.id} className={`card${c.internal ? " internal" : ""}`}>
              <strong>{c.author}{c.internal ? " · internal note (HR only)" : c.from_hr ? " · HR" : ""} <span className="muted">{when(c.at)}</span></strong>
              <span className="pre">{c.body}</span>
            </li>
          ))}</ul>
        )}
        <Reply id={t.ticket_id} hr={hr} resolved={t.status === "resolved"} />
      </section>
    </div>
  );
}

function Reply({ id, hr, resolved }: { id: number; hr: boolean; resolved: boolean }) {
  const qc = useQueryClient();
  const [body, setBody] = useState("");
  const [internal, setInternal] = useState(false);
  const send = useMutation({ mutationFn: () => api.commentTicket(id, body.trim(), internal), onSuccess: () => { setBody(""); setInternal(false); qc.invalidateQueries({ queryKey: ["tickets"] }); } });
  return (
    <form className="form" onSubmit={(e) => { e.preventDefault(); send.mutate(); }}>
      <label className="wide">Reply<textarea required rows={3} maxLength={2000} value={body} onChange={(e) => setBody(e.target.value)} /></label>
      {hr && <label className="check"><input type="checkbox" checked={internal} onChange={(e) => setInternal(e.target.checked)} /> Internal note (the employee does not see it)</label>}
      {!hr && resolved && <p className="muted wide">Replying reopens the ticket.</p>}
      <div className="buttons"><button className="primary" disabled={send.isPending || !body.trim()}>{internal ? "Save internal note" : hr ? "Send reply to the employee" : "Send"}</button></div>
      {send.isError && <p className="error wide">{errorText(send.error)}</p>}
    </form>
  );
}

function Handle({ t }: { t: TicketView }) {
  const qc = useQueryClient();
  const team = useQuery({ queryKey: ["tickets", "team"], queryFn: api.helpDeskTeam });
  const change = useMutation({ mutationFn: (b: { status?: string; priority?: string; assignee_code?: string }) => api.updateTicket(t.ticket_id, b),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["tickets"] }) });
  const assigned = t.assignee_code ?? "";
  return (
    <div className="inline-form">
      <label>Handled by<select value={assigned} disabled={change.isPending} onChange={(e) => change.mutate({ assignee_code: e.target.value })}>
        <option value="">Nobody yet</option>{team.data?.map((m) => <option key={m.employee_code} value={m.employee_code}>{m.full_name}</option>)}</select></label>
      <label>Priority<select value={t.priority} disabled={change.isPending} onChange={(e) => change.mutate({ priority: e.target.value })}>
        {["low", "normal", "high"].map((p) => <option key={p} value={p}>{humanize(p)}</option>)}</select></label>
      <label>Status<select value={t.status} disabled={change.isPending} onChange={(e) => change.mutate({ status: e.target.value })}>
        {["open", "in_progress", "resolved"].map((p) => <option key={p} value={p}>{humanize(p)}</option>)}</select></label>
      {change.isError && <p className="error">{errorText(change.error)}</p>}
    </div>
  );
}
