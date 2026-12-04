import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";

export default function WorkflowsPage() {
  const [status, setStatus] = useState("open");
  const [open, setOpen] = useState<number | null>(null);
  const list = useQuery({ queryKey: ["workflows", status], queryFn: () => api.workflows(status || undefined) });

  return (
    <div className="page">
      <h2>Onboarding, exits and transfers</h2>
      <label className="inline">Show
        <select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="open">Open</option><option value="completed">Completed</option><option value="cancelled">Cancelled</option><option value="">All</option>
        </select>
      </label>
      {list.isPending ? <p className="muted">Loading…</p> : list.isError ? <p className="error">{errorText(list.error)}</p> : list.data.length === 0 ? <p className="muted">None.</p> : (
        <ul className="stack">{list.data.map((w) => (
          <li key={w.id} className="card">
            <div className="row-head">
              <span>
                <strong>{humanize(w.kind)}</strong> · <Link to={`/people/${w.employee_code}`}>{w.employee_code}</Link>
                {" "}· {w.tasks_done}/{w.tasks_total} tasks done{w.overdue_tasks > 0 && <span className="error"> · {w.overdue_tasks} overdue</span>}
                <span className="muted"> · started {w.started_at.slice(0, 10)}</span>
              </span>
              <button aria-expanded={open === w.id} onClick={() => setOpen(open === w.id ? null : w.id)}>{open === w.id ? "Hide tasks" : "Show tasks"}</button>
            </div>
            {open === w.id && <Tasks id={w.id} />}
          </li>
        ))}</ul>
      )}
    </div>
  );
}

function Tasks({ id }: { id: number }) {
  const q = useQuery({ queryKey: ["workflow", id], queryFn: () => api.workflow(id) });
  if (q.isPending) return <p className="muted">Loading…</p>;
  if (q.isError) return <p className="error">{errorText(q.error)}</p>;
  return (
    <table className="grid"><thead><tr><th>Task</th><th>Owner</th><th>Due</th><th>Status</th></tr></thead>
      <tbody>{q.data.tasks.map((t) => (
        <tr key={t.id}><td>{t.title}</td><td>{t.owner_department}</td><td className={t.overdue ? "error" : ""}>{t.due_date}</td><td>{humanize(t.status)}</td></tr>
      ))}</tbody></table>
  );
}
