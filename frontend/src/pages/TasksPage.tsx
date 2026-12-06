import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Me, Task } from "../types";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge from "../components/ui/StatusBadge";

/** Tasks for the person's department (IT, Finance, HR, Admin). Completing the last task of a workflow applies it to the employee record. */
export default function TasksPage({ user }: { user: Me }) {
  const [scope, setScope] = useState<"mine" | "all">("mine");
  const q = useQuery({ queryKey: ["tasks", scope], queryFn: () => api.tasks(scope) });
  return (
    <div className="page">
      <PageHeader title="My department's tasks" description="Onboarding, exit and transfer tasks for your department. Finishing the last task of a workflow applies it to the employee record." />
      {user.permissions.includes("lifecycle.read_all") && (
        <div className="ui-toolbar">
          <label>Department<select value={scope} onChange={(e) => setScope(e.target.value as "mine" | "all")}>
            <option value="mine">My department</option><option value="all">All departments</option></select></label>
        </div>
      )}
      {q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p> : q.data.length === 0 ? <EmptyState title="No open tasks" /> : (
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
    <li className="ui-card">
      <div className="title-row">
        <h3>{task.title}</h3>
        {task.overdue && <StatusBadge tone="bad">Overdue</StatusBadge>}
      </div>
      <dl className="facts">
        <div><dt>Workflow</dt><dd>{humanize(task.workflow_kind ?? "")} for {task.employee_code}</dd></div>
        <div><dt>Department</dt><dd>{task.owner_department}</dd></div>
        <div><dt>Due</dt><dd className="ui-num">{task.due_date}</dd></div>
      </dl>
      <form className="inline-form" onSubmit={(e) => { e.preventDefault(); done.mutate(); }}>
        <label>Note (optional)<input maxLength={200} placeholder="e.g. Laptop L-2201 issued" value={note} onChange={(e) => setNote(e.target.value)} /></label>
        <button className="primary" disabled={done.isPending}>Mark done</button>
      </form>
      {done.isError && <p className="error" role="alert">{errorText(done.error)}</p>}
      {done.data?.workflow_completed && <p className="ui-callout info" role="status">That was the last task: the workflow is complete.</p>}
    </li>
  );
}
