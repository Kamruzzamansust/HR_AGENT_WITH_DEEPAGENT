import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";

/** The HR help desk queue, soonest due first. Open a ticket to read and answer it (that read is audited). */
export default function HelpdeskQueuePage() {
  const [f, setF] = useState<{ status: string; mine: boolean; overdue: boolean }>({ status: "", mine: false, overdue: false });
  const q = useQuery({ queryKey: ["tickets", "queue", f], queryFn: () => api.ticketQueue(f) });
  return (
    <div className="page">
      <h2>Help desk queue</h2>
      <div className="inline-form">
        <label>Status<select value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}>
          <option value="">Not resolved</option>{["open", "in_progress", "resolved"].map((s) => <option key={s} value={s}>{humanize(s)}</option>)}</select></label>
        <label className="check"><input type="checkbox" checked={f.mine} onChange={(e) => setF({ ...f, mine: e.target.checked })} /> Mine</label>
        <label className="check"><input type="checkbox" checked={f.overdue} onChange={(e) => setF({ ...f, overdue: e.target.checked })} /> Overdue</label>
      </div>
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <p className="muted">Nothing here.</p> : (
        <table className="grid">
          <thead><tr><th>#</th><th>Subject</th><th>From</th><th>Topic</th><th>Priority</th><th>Status</th><th>Due</th><th>First reply</th><th>Handled by</th></tr></thead>
          <tbody>{q.data.map((t) => (
            <tr key={t.ticket_id}>
              <td>{t.ticket_id}</td><td><Link to={`/helpdesk/${t.ticket_id}`}>{t.subject}</Link></td><td>{t.employee_name} <span className="muted">{t.employee_code}</span></td>
              <td>{humanize(t.category)}</td><td>{humanize(t.priority)}</td><td>{humanize(t.status)}</td>
              <td>{t.due_at?.replace("T", " ").slice(0, 16) ?? "—"}{t.overdue && <strong className="error"> · overdue</strong>}</td>
              <td>{t.first_response_at ? t.first_response_at.replace("T", " ").slice(0, 16) : <span className="muted">none yet</span>}</td>
              <td>{t.assignee ?? <span className="muted">nobody</span>}</td>
            </tr>
          ))}</tbody>
        </table>
      )}
    </div>
  );
}
