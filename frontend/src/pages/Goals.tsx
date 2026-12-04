import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Goal, GoalIn } from "../types";

const EMPTY: GoalIn = { title: "", measure: "", weight: 20, progress: 0, status: "active", parent_goal_id: null };

/** A person's weighted goals in a cycle, each optionally aligned to one of their reviewer's goals, with check-ins.
 * Editable by the person or their reviewer while the cycle is open; the server checks both. */
export default function Goals({ cycle, goals, editable, employeeCode }: { cycle: string; goals: Goal[]; editable: boolean; employeeCode?: string }) {
  const [editing, setEditing] = useState<number | "new" | null>(null);
  const [open, setOpen] = useState<number | null>(null); // the goal whose check-ins are shown
  const total = goals.filter((g) => g.status !== "dropped").reduce((n, g) => n + g.weight, 0);
  const cols = 6;
  return (
    <section>
      <h3>Goals <span className="muted">({total}% of 100% set)</span></h3>
      {goals.length === 0 ? <p className="muted">No goals yet.</p> : (
        <table className="grid"><thead><tr><th>Goal</th><th>Measure</th><th>Weight</th><th>Progress</th><th>Status</th><th></th></tr></thead>
          <tbody>{goals.flatMap((g) => editing === g.id ? [
            <tr key={g.id}><td colSpan={cols}><GoalForm cycle={cycle} employeeCode={employeeCode} goal={g} onDone={() => setEditing(null)} /></td></tr>,
          ] : [
            <tr key={g.id}>
              <td>{g.title}{g.parent_title && <div className="muted small">Aligned to: {g.parent_title}</div>}</td>
              <td>{g.measure}</td><td>{g.weight}%</td>
              <td>{g.progress}%{g.last_checkin && <div className="muted small">checked in {g.last_checkin.slice(0, 10)}</div>}</td>
              <td>{humanize(g.status)}</td>
              <td className="buttons">{editable && <button onClick={() => setEditing(g.id)}>Edit</button>}
                <button onClick={() => setOpen(open === g.id ? null : g.id)}>{open === g.id ? "Hide check-ins" : "Check-ins"}</button></td>
            </tr>,
            ...(open === g.id ? [<tr key={`${g.id}-c`}><td colSpan={cols}><Checkins goal={g} canWrite={editable && g.status === "active"} /></td></tr>] : []),
          ])}</tbody></table>
      )}
      {editable && (editing === "new" ? <GoalForm cycle={cycle} employeeCode={employeeCode} onDone={() => setEditing(null)} />
        : <button onClick={() => setEditing("new")}>Add a goal</button>)}
    </section>
  );
}

function GoalForm({ cycle, employeeCode, goal, onDone }: { cycle: string; employeeCode?: string; goal?: Goal; onDone: () => void }) {
  const qc = useQueryClient();
  const [f, setF] = useState<GoalIn>(goal ? { title: goal.title, measure: goal.measure, weight: goal.weight, progress: goal.progress, status: goal.status,
    parent_goal_id: goal.parent_goal_id ?? null } : EMPTY);
  const parents = useQuery({ queryKey: ["manager-goals", cycle, employeeCode], queryFn: () => api.managerGoals(cycle, employeeCode) });
  const save = useMutation({
    mutationFn: () => api.saveGoal(cycle, { ...f, title: f.title.trim(), measure: f.measure.trim() }, goal?.id, employeeCode),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["reviews"] }); onDone(); },
  });
  const num = (v: string) => Number(v) || 0;
  return (
    <form className="form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
      <label className="wide">Goal<input required minLength={3} maxLength={120} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></label>
      <label className="wide">How it is measured<input required minLength={3} maxLength={200} value={f.measure} onChange={(e) => setF({ ...f, measure: e.target.value })} /></label>
      <label className="wide">Supports the manager's goal
        <select value={f.parent_goal_id ?? ""} onChange={(e) => setF({ ...f, parent_goal_id: e.target.value ? Number(e.target.value) : null })}>
          <option value="">Not aligned</option>{parents.data?.map((p) => <option key={p.id} value={p.id}>{p.title}</option>)}
        </select>
      </label>
      <label>Weight (%)<input required type="number" min={5} max={100} value={f.weight} onChange={(e) => setF({ ...f, weight: num(e.target.value) })} /></label>
      <label>Progress (%)<input required type="number" min={0} max={100} value={f.progress} onChange={(e) => setF({ ...f, progress: num(e.target.value) })} /></label>
      <label>Status<select value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}>
        {["active", "done", "dropped"].map((s) => <option key={s} value={s}>{humanize(s)}</option>)}</select></label>
      <div className="buttons"><button className="primary" disabled={save.isPending}>Save goal</button><button type="button" onClick={onDone}>Cancel</button></div>
      {save.isError && <p className="error wide">{errorText(save.error)}</p>}
    </form>
  );
}

/** A goal's progress updates, newest first, and a form to add one. */
function Checkins({ goal, canWrite }: { goal: Goal; canWrite: boolean }) {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["checkins", goal.id], queryFn: () => api.goalCheckins(goal.id) });
  const [progress, setProgress] = useState(goal.progress);
  const [note, setNote] = useState("");
  const add = useMutation({
    mutationFn: () => api.goalCheckin(goal.id, progress, note.trim()),
    onSuccess: () => { setNote(""); ["checkins", "reviews"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); },
  });
  return (
    <div>
      {canWrite && (
        <form className="inline-form" onSubmit={(e) => { e.preventDefault(); add.mutate(); }}>
          <label>Progress (%)<input type="number" min={0} max={100} value={progress} onChange={(e) => setProgress(Number(e.target.value) || 0)} /></label>
          <label>What happened<input required minLength={3} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} /></label>
          <button disabled={add.isPending}>Check in</button>
          {add.isError && <span className="error"> {errorText(add.error)}</span>}
        </form>
      )}
      {list.data?.length ? (
        <ul className="plain">{list.data.map((c) => <li key={c.at}><strong>{c.progress}%</strong> {c.note} <span className="muted">· {c.by}, {c.at.slice(0, 10)}</span></li>)}</ul>
      ) : <p className="muted">No check-ins yet.</p>}
    </div>
  );
}
