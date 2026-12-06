import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Me, TicketView } from "../types";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";

const when = (iso: string | null) => (iso ? iso.replace("T", " ").slice(0, 16) : "—");

/** One ticket and its thread. The person who raised it sees HR's replies; HR also sees internal notes and handles the ticket. */
export default function TicketPage({ user }: { user: Me }) {
  const id = Number(useParams().id);
  const q = useQuery({ queryKey: ["tickets", "one", id], queryFn: () => api.ticket(id) });
  if (q.isPending) return <div className="page"><Loading /></div>;
  if (q.isError) return <div className="page"><p className="error" role="alert">{errorText(q.error)}</p></div>;
  const t = q.data;
  const hr = t.employee_code !== null; // the server includes who raised it only for HR
  return (
    <div className="page">
      <PageHeader back={{ to: hr ? "/helpdesk/queue" : "/helpdesk", label: hr ? "Help desk queue" : "Help desk" }} title={<><span className="muted ui-num">#{t.ticket_id}</span> {t.subject}</>}
        meta={<><Status value={t.status} /><StatusBadge tone={t.priority === "high" ? "warn" : "neutral"}>{humanize(t.priority)} priority</StatusBadge><span>{humanize(t.category)}</span></>} />
      <dl className="facts">
        <div><dt>Opened</dt><dd className="ui-num">{when(t.opened)}</dd></div>
        {t.due_at && <div><dt>Due</dt><dd className="ui-num">{when(t.due_at)}</dd></div>}
        {t.assignee && <div><dt>Handled by</dt><dd>{t.assignee}</dd></div>}
        {hr && <div><dt>From</dt><dd>{t.employee_name} <span className="muted ui-num">{t.employee_code}</span></dd></div>}
      </dl>
      {t.details && <section aria-labelledby="details-title"><h3 id="details-title">Details</h3><p className="pre">{t.details}</p></section>}
      {hr && user.permissions.includes("ticket.manage") && <Handle t={t} />}
      <section aria-labelledby="replies-title">
        <h3 id="replies-title">Replies</h3>
        {t.comments.length === 0 ? <EmptyState title="No replies yet" /> : (
          <ul className="stack">{t.comments.map((c) => (
            <li key={c.id} className={`card${c.internal ? " internal" : ""}`}>
              <span className="title-row"><strong>{c.author}</strong>
                {c.internal ? <StatusBadge tone="warn">Internal note, HR only</StatusBadge> : c.from_hr && <StatusBadge>HR</StatusBadge>}
                <span className="muted ui-num">{when(c.at)}</span></span>
              <span className="pre">{c.body}</span>
            </li>
          ))}</ul>
        )}
      </section>
      <section aria-labelledby="reply-title">
        <h3 id="reply-title">{hr ? "Reply or add a note" : "Reply"}</h3>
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
      {!hr && resolved && <p className="ui-help wide">Replying reopens the ticket.</p>}
      <div className="buttons wide"><button className="primary" disabled={send.isPending || !body.trim()}>{internal ? "Save internal note" : hr ? "Send reply to the employee" : "Send reply"}</button></div>
      {send.isError && <p className="error wide" role="alert">{errorText(send.error)}</p>}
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
    <section aria-labelledby="handle-title" className="ui-card">
      <h3 id="handle-title">Handle the ticket</h3>
      <div className="ui-toolbar">
      <label>Handled by<select value={assigned} disabled={change.isPending} onChange={(e) => change.mutate({ assignee_code: e.target.value })}>
        <option value="">Nobody yet</option>{team.data?.map((m) => <option key={m.employee_code} value={m.employee_code}>{m.full_name}</option>)}</select></label>
      <label>Priority<select value={t.priority} disabled={change.isPending} onChange={(e) => change.mutate({ priority: e.target.value })}>
        {["low", "normal", "high"].map((p) => <option key={p} value={p}>{humanize(p)}</option>)}</select></label>
      <label>Status<select value={t.status} disabled={change.isPending} onChange={(e) => change.mutate({ status: e.target.value })}>
        {["open", "in_progress", "resolved"].map((p) => <option key={p} value={p}>{humanize(p)}</option>)}</select></label>
      </div>
      {change.isError && <p className="error" role="alert">{errorText(change.error)}</p>}
    </section>
  );
}
