import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Me, ReviewCycle, ReviewCycleIn } from "../types";

/** HR runs review cycles: create, open, then the HR manager calibrates and closes. The server enforces the order and who may do each step. */
const CONFIRM: Record<string, string> = {
  open: "Open this cycle? Every current employee gets a review form and a notification now.",
  close: "Close this cycle? Final ratings become permanent appraisals and everyone is notified. This cannot be undone.",
};

export default function ReviewCyclesPage({ user }: { user: Me }) {
  const qc = useQueryClient();
  const calibrator = user.permissions.includes("performance.calibrate");
  const cycles = useQuery({ queryKey: ["reviews", "cycles"], queryFn: api.reviewCycles });
  const [open, setOpen] = useState<string | null>(null);
  const step = useMutation({
    mutationFn: ({ code, s }: { code: string; s: "open" | "calibration" | "close" }) => api.cycleStep(code, s),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["reviews"] }),
  });
  const actions = (c: ReviewCycle): ["open" | "calibration" | "close", string][] =>
    c.status === "draft" ? [["open", "Open"]] : !calibrator ? [] : c.status === "open" ? [["calibration", "Start calibration"]] : c.status === "calibration" ? [["close", "Close cycle"]] : [];

  return (
    <div className="page">
      <h2>Review cycles</h2>
      {cycles.isPending ? <p className="muted">Loading…</p> : cycles.isError ? <p className="error">{errorText(cycles.error)}</p> : (
        <table className="grid"><thead><tr><th>Cycle</th><th>Period</th><th>Status</th><th>Self sent</th><th>Manager sent</th><th>Final set</th><th></th></tr></thead>
          <tbody>{cycles.data.map((c) => (
            <tr key={c.code}>
              <td><button className="link" onClick={() => setOpen(open === c.code ? null : c.code)}>{c.name}</button> <span className="muted">{c.code}</span></td>
              <td>{c.period_start} – {c.period_end}</td><td>{humanize(c.status)}</td>
              <td>{c.self_done}/{c.forms}</td><td>{c.manager_done}/{c.forms}</td><td>{c.calibrated}/{c.forms}</td>
              <td>{actions(c).map(([s, label]) => <button key={s} disabled={step.isPending} onClick={() => (!CONFIRM[s] || window.confirm(CONFIRM[s])) && step.mutate({ code: c.code, s })}>{label}</button>)}
                {c.status === "draft" && <EditDraft c={c} />}</td>
            </tr>
          ))}</tbody></table>
      )}
      {step.isError && <p className="error">{errorText(step.error)}</p>}
      {open && <Detail code={open} />}
      <NewCycle />
    </div>
  );
}

function Detail({ code }: { code: string }) {
  const q = useQuery({ queryKey: ["reviews", "cycle", code], queryFn: () => api.cycleDetail(code) });
  if (q.isPending) return <p className="muted">Loading…</p>;
  if (q.isError) return <p className="error">{errorText(q.error)}</p>;
  const d = q.data;
  return (
    <section>
      <h3>{d.name}</h3>
      <table className="grid"><thead><tr><th>Rating</th>{["1", "2", "3", "4", "5"].map((n) => <th key={n}>{n}</th>)}</tr></thead>
        <tbody>{(["manager_rating", "final_rating"] as const).map((k) => (
          <tr key={k}><td>{humanize(k)}</td>{["1", "2", "3", "4", "5"].map((n) => <td key={n}>{d.rating_spread[k][n]}</td>)}</tr>
        ))}</tbody></table>
      <p className="muted">People's ratings, not a quota: calibration checks that managers rate on the same standard.</p>
      <table className="grid"><thead><tr><th>Person</th><th>Department</th><th>Reviewer</th><th>Status</th><th>Self</th><th>Manager</th><th>Final</th></tr></thead>
        <tbody>{d.forms.map((f) => (
          <tr key={f.id}><td><Link to={f.own ? "/reviews" : `/reviews/forms/${f.id}`}>{f.full_name}</Link> <span className="muted">{f.code}{f.emp_status !== "active" && f.emp_status !== "probation" ? ` · ${humanize(f.emp_status)}` : ""}</span></td>
            <td>{f.dept ?? "—"}</td><td>{f.manager ?? "—"}</td><td>{humanize(f.status)}</td><td>{f.self_rating ?? "—"}</td><td>{f.manager_rating ?? "—"}</td><td>{f.final_rating ?? "—"}</td></tr>
        ))}</tbody></table>
    </section>
  );
}

function NewCycle() {
  const qc = useQueryClient();
  const [f, setF] = useState<ReviewCycleIn>({ code: "", name: "", period_start: "", period_end: "", self_due: "", manager_due: "" });
  const save = useMutation({
    mutationFn: () => api.createCycle({ ...f, code: f.code.trim().toUpperCase(), name: f.name.trim() }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["reviews"] }); setF({ code: "", name: "", period_start: "", period_end: "", self_due: "", manager_due: "" }); },
  });
  const date = (k: keyof ReviewCycleIn, label: string) => (
    <label>{label}<input required type="date" value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></label>
  );
  return (
    <details className="card">
      <summary>New cycle</summary>
      <form className="form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
        <label>Code<input required pattern="[0-9]{4}-[A-Za-z0-9]{2,8}" placeholder="2027-H1" value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} /></label>
        <label>Name<input required minLength={3} maxLength={80} placeholder="Mid-year review 2027" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
        {date("period_start", "Period from")}{date("period_end", "Period to")}{date("self_due", "Self reviews due")}{date("manager_due", "Manager reviews due")}
        <p className="muted wide">Created as a draft. Opening it creates a review for every current employee, with their manager today as reviewer, and notifies them.</p>
        <div className="buttons"><button className="primary" disabled={save.isPending}>Create draft</button></div>
        {save.isError && <p className="error wide">{errorText(save.error)}</p>}
      </form>
    </details>
  );
}

/** Correct a draft's name and dates, or delete it. An opened cycle keeps its dates. */
function EditDraft({ c }: { c: ReviewCycle }) {
  const qc = useQueryClient();
  const [f, setF] = useState({ name: c.name, period_start: c.period_start, period_end: c.period_end, self_due: c.self_due, manager_due: c.manager_due });
  const done = () => qc.invalidateQueries({ queryKey: ["reviews"] });
  const save = useMutation({ mutationFn: () => api.updateCycle(c.code, f), onSuccess: done });
  const drop = useMutation({ mutationFn: () => api.deleteCycle(c.code), onSuccess: done });
  const date = (k: keyof typeof f, label: string) => <label>{label}<input required type="date" value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></label>;
  return (
    <details>
      <summary>Edit draft</summary>
      <form className="form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
        <label className="wide">Name<input required minLength={3} maxLength={80} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
        {date("period_start", "Period from")}{date("period_end", "Period to")}{date("self_due", "Self reviews due")}{date("manager_due", "Manager reviews due")}
        <div className="buttons"><button className="primary" disabled={save.isPending}>Save</button>
          <button type="button" disabled={drop.isPending} onClick={() => window.confirm(`Delete the draft ${c.code}?`) && drop.mutate()}>Delete draft</button></div>
        {(save.error ?? drop.error) && <p className="error wide">{errorText(save.error ?? drop.error)}</p>}
      </form>
    </details>
  );
}
