import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import Drawer from "../components/ui/Drawer";
import StatusBadge, { Status } from "../components/ui/StatusBadge";
import type { Workflow } from "../types";

export default function WorkflowsPage() {
  const [status, setStatus] = useState("open");
  const [open, setOpen] = useState<Workflow | null>(null);
  const list = useQuery({ queryKey: ["workflows", status], queryFn: () => api.workflows(status || undefined) });

  return (
    <div className="page">
      <PageHeader title="Onboarding, exits and transfers" description="Each workflow and how far its department tasks have got." />
      <div className="ui-toolbar">
        <label>Status
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="open">Open</option><option value="completed">Completed</option><option value="cancelled">Cancelled</option><option value="">All</option>
          </select>
        </label>
      </div>
      {list.isPending ? <Loading /> : list.isError ? <p className="error" role="alert">{errorText(list.error)}</p> : list.data.length === 0
        ? <EmptyState title={status === "open" ? "No open workflows" : "No workflows with this status"} /> : (
        <div className="table-wrap"><table className="grid">
          <thead><tr><th>Workflow</th><th>Employee</th><th>Started</th><th className="num">Tasks done</th><th>Status</th><th><span className="sr-only">Actions</span></th></tr></thead>
          <tbody>{list.data.map((w) => (
            <tr key={w.id}>
              <td>{humanize(w.kind)}</td>
              <td><Link to={`/people/${w.employee_code}`}>{w.employee_code}</Link></td>
              <td className="ui-num">{w.started_at.slice(0, 10)}</td>
              <td className="num">{w.tasks_done} of {w.tasks_total}</td>
              <td><span className="badges"><Status value={w.status} />{w.overdue_tasks > 0 && <StatusBadge tone="bad"><span className="ui-num">{w.overdue_tasks}</span> overdue</StatusBadge>}</span></td>
              <td className="actions"><button aria-label={`Show tasks of ${humanize(w.kind)} for ${w.employee_code}`} onClick={() => setOpen(w)}>Show tasks</button></td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
      <Drawer open={!!open} title={open ? `${humanize(open.kind)} for ${open.employee_code}` : ""} onClose={() => setOpen(null)}>
        {open && <Tasks id={open.id} />}
      </Drawer>
    </div>
  );
}

function Tasks({ id }: { id: number }) {
  const q = useQuery({ queryKey: ["workflow", id], queryFn: () => api.workflow(id) });
  if (q.isPending) return <Loading />;
  if (q.isError) return <p className="error" role="alert">{errorText(q.error)}</p>;
  if (q.data.tasks.length === 0) return <EmptyState title="No tasks in this workflow" />;
  return (
    <div className="table-wrap"><table className="grid"><thead><tr><th>Task</th><th>Owner</th><th>Due</th><th>Status</th></tr></thead>
      <tbody>{q.data.tasks.map((t) => (
        <tr key={t.id}><td>{t.title}</td><td>{t.owner_department}</td><td className="ui-num">{t.due_date}</td>
          <td><span className="badges"><Status value={t.status} />{t.overdue && <StatusBadge tone="bad">Overdue</StatusBadge>}</span></td></tr>
      ))}</tbody></table></div>
  );
}
