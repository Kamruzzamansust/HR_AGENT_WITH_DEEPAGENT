import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize, isoDay } from "../format";
import type { Me } from "../types";

/** HR's view of mandatory training across the company, training budgets, and the PIPs that are due for review. */
export default function TrainingPage({ user }: { user: Me }) {
  const qc = useQueryClient();
  const report = useQuery({ queryKey: ["training", "report"], queryFn: api.trainingReport });
  const overdue = useQuery({ queryKey: ["development", "overdue"], queryFn: () => api.mandatoryTraining(undefined, true) });
  const pips = useQuery({ queryKey: ["development", "active-pips"], queryFn: api.activePips });
  const done = useMutation({ mutationFn: (id: number) => api.completeTraining(id, isoDay(new Date())), onSuccess: () => ["development", "training"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })) });
  return (
    <div className="page">
      <h2>Training and development</h2>
      {report.isPending && <p className="muted">Loading…</p>}
      {report.isError && <p className="error">{errorText(report.error)}</p>}
      {report.data && (
        <section>
          <h3>Mandatory training completion</h3>
          <table className="grid"><thead><tr><th>Programme</th><th>Assigned</th><th>Completed</th><th>Overdue</th><th>Completion</th></tr></thead>
            <tbody>{report.data.programmes.map((p) => <tr key={p.programme}><td>{p.programme}</td><td>{p.assigned}</td><td>{p.completed}</td><td>{p.overdue}</td><td>{p.completion_pct}%</td></tr>)}</tbody></table>
          <table className="grid"><thead><tr><th>Department</th><th>People</th><th>Assigned</th><th>Completed</th><th>Overdue</th><th>Completion</th></tr></thead>
            <tbody>{report.data.departments.map((d) => <tr key={d.department}><td>{d.department}</td><td>{d.employees}</td><td>{d.assigned}</td><td>{d.completed}</td><td>{d.overdue}</td><td>{d.completion_pct}%</td></tr>)}</tbody></table>
          <p className="muted">{report.data.note}</p>
        </section>
      )}
      <Budgets canEdit={user.permissions.includes("training.budget")} />
      <section>
        <h3>Overdue</h3>
        {overdue.isPending && <p className="muted">Loading…</p>}
        {overdue.isError && <p className="error">{errorText(overdue.error)}</p>}
        {overdue.data && (overdue.data.items.length === 0 ? <p className="muted">Nothing overdue.</p> : (
          <table className="grid"><thead><tr><th>Person</th><th>Programme</th><th>Due</th><th>Status</th><th></th></tr></thead>
            <tbody>{overdue.data.items.map((t) => (
              <tr key={t.record_id}><td><Link to={`/people/${t.employee_code}`}>{t.employee_code}</Link></td><td>{t.programme}</td><td>{t.due_date} <span className="error">({t.days_overdue} days)</span></td>
                <td>{humanize(t.status)}</td><td><button disabled={done.isPending} onClick={() => done.mutate(t.record_id)}>Mark completed today</button></td></tr>
            ))}</tbody></table>
        ))}
        {overdue.data?.truncated && <p className="muted">Showing the first 300.</p>}
        {done.isError && <p className="error">{errorText(done.error)}</p>}
      </section>
      <section>
        <h3>Active PIPs</h3>
        {pips.isPending && <p className="muted">Loading…</p>}
        {pips.isError && <p className="error">{errorText(pips.error)}</p>}
        {pips.data && (pips.data.length === 0 ? <p className="muted">None.</p> : (
          <table className="grid"><thead><tr><th>Person</th><th>From</th><th>To</th><th></th></tr></thead>
            <tbody>{pips.data.map((p) => (
              <tr key={p.employee_code + p.started_on}><td><Link to={`/people/${p.employee_code}`}>{p.employee_code}</Link></td><td>{p.started_on}</td><td>{p.ends_on}</td>
                <td>{p.review_due ? <strong className="error">Review due</strong> : `${p.days_left} days left`}</td></tr>
            ))}</tbody></table>
        ))}
      </section>
    </div>
  );
}

/** Each department's training budget for a year: amount, spend committed by approved course requests, pending requests, what is left. */
function Budgets({ canEdit }: { canEdit: boolean }) {
  const qc = useQueryClient();
  const [year, setYear] = useState(new Date().getFullYear());
  const rows = useQuery({ queryKey: ["budgets", year], queryFn: () => api.budgets(year) });
  const [edit, setEdit] = useState<{ code: string; amount: string } | null>(null);
  const save = useMutation({
    mutationFn: () => api.setBudget(edit!.code, year, Number(edit!.amount)),
    onSuccess: () => { setEdit(null); qc.invalidateQueries({ queryKey: ["budgets"] }); },
  });
  const bdt = (n: number | null) => (n == null ? "—" : n.toLocaleString());
  return (
    <section>
      <h3>Training budgets <select aria-label="Year" value={year} onChange={(e) => { setEdit(null); setYear(Number(e.target.value)); }}>
        {[year - 1, year, year + 1].map((y) => <option key={y} value={y}>{y}</option>)}</select></h3>
      {rows.isError && <p className="error">{errorText(rows.error)}</p>}
      {rows.data && (
        <table className="grid"><thead><tr><th>Department</th><th>Budget (BDT)</th><th>Committed</th><th>Pending</th><th>Remaining</th>{canEdit && <th></th>}</tr></thead>
          <tbody>{rows.data.map((b) => (
            <tr key={b.department_code}><td>{b.department}</td>
              <td>{edit?.code === b.department_code ? (
                <form className="inline-form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
                  <input type="number" min={0} required aria-label="Budget" value={edit.amount} onChange={(e) => setEdit({ ...edit, amount: e.target.value })} />
                  <button className="primary" disabled={save.isPending}>Save</button><button type="button" onClick={() => setEdit(null)}>Cancel</button>
                </form>) : bdt(b.budget)}</td>
              <td>{bdt(b.committed)}</td><td>{bdt(b.pending)}</td>
              <td className={b.remaining != null && b.remaining < 0 ? "error" : ""}>{bdt(b.remaining)}</td>
              {canEdit && <td>{edit?.code !== b.department_code && <button onClick={() => setEdit({ code: b.department_code, amount: String(b.budget ?? "") })}>Set</button>}</td>}
            </tr>
          ))}</tbody></table>
      )}
      {save.isError && <p className="error">{errorText(save.error)}</p>}
    </section>
  );
}

