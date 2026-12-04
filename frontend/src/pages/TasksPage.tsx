import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Me, Task } from "../types";

/** Tasks for the person's department (IT, Finance, HR, Admin). Completing the last task of a workflow applies it to the employee record. */
export default function TasksPage({ user }: { user: Me }) {
  const [scope, setScope] = useState<"mine" | "all">("mine");
  const q = useQuery({ queryKey: ["tasks", scope], queryFn: () => api.tasks(scope) });
  return (
    <div className="page">
      <h2>My department's tasks</h2>
      {user.permissions.includes("lifecycle.read_all") && (
        <label className="inline">Show<select value={scope} onChange={(e) => setScope(e.target.value as "mine" | "all")}>
          <option value="mine">My department</option><option value="all">All departments</option></select></label>
      )}
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <p className="muted">No open tasks.</p> : (
        <ul className="stack">{q.data.map((t) => <TaskItem key={t.id} task={t} />)}</ul>
      )}
    </div>
  );
}

function TaskItem({ task }: { task: Task }) {
  const qc = useQueryClient();
  const [note, setNote] = useState("");
  const done = useMutation({
    mutationFn: () => api.completeTask(task.id, note.trim() || undefined),
    onSuccess: () => ["tasks", "workflows", "workflow", "dashboard", "people", "person"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })),
  });
  return (
    <li className="card">
      <strong>{task.title}</strong>
      <span className="muted">{humanize(task.workflow_kind ?? "")} for {task.employee_code} · {task.owner_department} · due <span className={task.overdue ? "error" : ""}>{task.due_date}</span></span>
      <form className="inline-form" onSubmit={(e) => { e.preventDefault(); done.mutate(); }}>
        <label>Note (optional)<input maxLength={200} placeholder="e.g. Laptop L-2201 issued" value={note} onChange={(e) => setNote(e.target.value)} /></label>
        <button className="primary" disabled={done.isPending}>Mark done</button>
      </form>
      {done.isError && <p className="error">{errorText(done.error)}</p>}
      {done.data?.workflow_completed && <p role="status">That was the last task: the workflow is complete.</p>}
    </li>
  );
}
