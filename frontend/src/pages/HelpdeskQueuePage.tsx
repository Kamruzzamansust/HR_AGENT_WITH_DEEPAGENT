import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";

/** The HR help desk queue, soonest due first. Open a ticket to read and answer it (that read is audited). */
export default function HelpdeskQueuePage() {
  const [f, setF] = useState<{ status: string; mine: boolean; overdue: boolean }>({ status: "", mine: false, overdue: false });
  const q = useQuery({ queryKey: ["tickets", "queue", f], queryFn: () => api.ticketQueue(f) });
  const filtered = f.status !== "" || f.mine || f.overdue;
  return (
    <div className="page">
      <PageHeader title="Help desk queue" description="Soonest due first. Opening a ticket is recorded." />
      <div className="ui-toolbar">
        <label>Status<select value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}>
          <option value="">Not resolved</option>{["open", "in_progress", "resolved"].map((s) => <option key={s} value={s}>{humanize(s)}</option>)}</select></label>
        <label className="check"><input type="checkbox" checked={f.mine} onChange={(e) => setF({ ...f, mine: e.target.checked })} /> Mine</label>
        <label className="check"><input type="checkbox" checked={f.overdue} onChange={(e) => setF({ ...f, overdue: e.target.checked })} /> Overdue</label>
      </div>
      {q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p>
        : q.data.length === 0 ? <EmptyState title={filtered ? "No tickets match these filters" : "No open tickets"} /> : (
        <div className="table-wrap"><table className="grid">
          <thead><tr><th className="num">Ticket</th><th>Subject</th><th>From</th><th>Topic</th><th>Priority</th><th>Status</th><th>Due</th><th>First reply</th><th>Handled by</th></tr></thead>
          <tbody>{q.data.map((t) => (
            <tr key={t.ticket_id}>
              <td className="num">#{t.ticket_id}</td><td><Link to={`/helpdesk/${t.ticket_id}`}>{t.subject}</Link></td><td>{t.employee_name} <span className="muted">{t.employee_code}</span></td>
              <td>{humanize(t.category)}</td><td><StatusBadge tone={t.priority === "high" ? "warn" : "neutral"}>{humanize(t.priority)}</StatusBadge></td><td><Status value={t.status} /></td>
              <td><span className="badges"><span className="ui-num">{t.due_at?.replace("T", " ").slice(0, 16) ?? "—"}</span>{t.overdue && <StatusBadge tone="bad">Overdue</StatusBadge>}</span></td>
              <td className="ui-num">{t.first_response_at ? t.first_response_at.replace("T", " ").slice(0, 16) : <span className="muted">None yet</span>}</td>
              <td>{t.assignee ?? <span className="muted">Nobody</span>}</td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
    </div>
  );
}
