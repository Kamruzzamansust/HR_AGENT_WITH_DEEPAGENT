import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, isoDay } from "../format";
import type { Me } from "../types";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";
import Drawer from "../components/ui/Drawer";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

/** HR's view of mandatory training across the company, training budgets, and the PIPs that are due for review. */
export default function TrainingPage({ user }: { user: Me }) {
  const qc = useQueryClient();
  const report = useQuery({ queryKey: ["training", "report"], queryFn: api.trainingReport });
  const overdue = useQuery({ queryKey: ["development", "overdue"], queryFn: () => api.mandatoryTraining(undefined, true) });
  const pips = useQuery({ queryKey: ["development", "active-pips"], queryFn: api.activePips });
  const done = useMutation({ mutationFn: (id: number) => api.completeTraining(id, isoDay(new Date())), onSuccess: () => ["development", "training"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })) });
  const tabs: Tab[] = [
    { id: "completion", label: "Completion" },
    { id: "overdue", label: overdue.data ? `Overdue (${overdue.data.items.length}${overdue.data.truncated ? "+" : ""})` : "Overdue" },
    { id: "budgets", label: "Budgets" },
    { id: "pips", label: "Improvement plans" },
  ];
  const [tab, setTab] = useTab(tabs.map((t) => t.id));
  return (
    <div className="page">
      <PageHeader title="Training and development" description="Mandatory training across the company, department training budgets and active improvement plans." />
      <Tabs tabs={tabs} active={tab} onChange={setTab} label="Training sections">
        {tab === "completion" && (
          report.isPending ? <Loading /> : report.isError ? <p className="error" role="alert">{errorText(report.error)}</p> : (
            <>
              <section aria-labelledby="prog-title">
                <h3 id="prog-title">Mandatory training by programme</h3>
                {report.data.programmes.length === 0 ? <EmptyState title="No mandatory programmes assigned" /> : (
                  <div className="table-wrap"><table className="grid"><thead><tr><th>Programme</th><th className="num">Assigned</th><th className="num">Completed</th><th className="num">Overdue</th><th className="num">Completion</th></tr></thead>
                    <tbody>{report.data.programmes.map((p) => <tr key={p.programme}><td>{p.programme}</td><td className="num">{p.assigned}</td><td className="num">{p.completed}</td><td className="num">{p.overdue}</td><td className="num">{p.completion_pct}%</td></tr>)}</tbody></table></div>
                )}
              </section>
              <section aria-labelledby="dept-title">
                <h3 id="dept-title">By department</h3>
                {report.data.departments.length === 0 ? <EmptyState title="No departments to show" /> : (
                  <div className="table-wrap"><table className="grid"><thead><tr><th>Department</th><th className="num">People</th><th className="num">Assigned</th><th className="num">Completed</th><th className="num">Overdue</th><th className="num">Completion</th></tr></thead>
                    <tbody>{report.data.departments.map((d) => <tr key={d.department}><td>{d.department}</td><td className="num">{d.employees}</td><td className="num">{d.assigned}</td><td className="num">{d.completed}</td><td className="num">{d.overdue}</td><td className="num">{d.completion_pct}%</td></tr>)}</tbody></table></div>
                )}
              </section>
              <p className="ui-help">{report.data.note}</p>
            </>
          )
        )}
        {tab === "overdue" && (
          <>
            {done.isError && <p className="error" role="alert">{errorText(done.error)}</p>}
            {overdue.isPending ? <Loading /> : overdue.isError ? <p className="error" role="alert">{errorText(overdue.error)}</p> : overdue.data.items.length === 0 ? <EmptyState title="No mandatory training is overdue" /> : (
              <div className="table-wrap"><table className="grid"><thead><tr><th>Person</th><th>Programme</th><th>Due</th><th className="num">Days overdue</th><th>Status</th><th><span className="sr-only">Actions</span></th></tr></thead>
                <tbody>{overdue.data.items.map((t) => (
                  <tr key={t.record_id}><td><Link to={`/people/${t.employee_code}`}>{t.employee_code}</Link></td><td>{t.programme}</td><td className="ui-num">{t.due_date}</td>
                    <td className="num">{t.days_overdue}</td><td><Status value={t.status} /></td>
                    <td className="actions"><button disabled={done.isPending} onClick={() => done.mutate(t.record_id)} aria-label={`Mark ${t.programme} for ${t.employee_code} completed today`}>Mark completed today</button></td></tr>
                ))}</tbody></table></div>
            )}
            {overdue.data?.truncated && <p className="ui-help">Showing the first 300.</p>}
          </>
        )}
        {tab === "budgets" && <Budgets canEdit={user.permissions.includes("training.budget")} />}
        {tab === "pips" && (
          pips.isPending ? <Loading /> : pips.isError ? <p className="error" role="alert">{errorText(pips.error)}</p> : pips.data.length === 0 ? <EmptyState title="No active improvement plans" /> : (
            <div className="table-wrap"><table className="grid"><thead><tr><th>Person</th><th>From</th><th>To</th><th className="num">Days left</th><th>Review</th></tr></thead>
              <tbody>{pips.data.map((p) => (
                <tr key={p.employee_code + p.started_on}><td><Link to={`/people/${p.employee_code}`}>{p.employee_code}</Link></td><td className="ui-num">{p.started_on}</td><td className="ui-num">{p.ends_on}</td>
                  <td className="num">{p.days_left}</td><td>{p.review_due ? <StatusBadge tone="bad">Review due</StatusBadge> : <StatusBadge>Not due</StatusBadge>}</td></tr>
              ))}</tbody></table></div>
          )
        )}
      </Tabs>
    </div>
  );
}

/** Each department's training budget for a year: amount, spend committed by approved course requests, pending requests, what is left. */
function Budgets({ canEdit }: { canEdit: boolean }) {
  const qc = useQueryClient();
  const [year, setYear] = useState(new Date().getFullYear());
  const rows = useQuery({ queryKey: ["budgets", year], queryFn: () => api.budgets(year) });
  const [edit, setEdit] = useState<{ code: string; name: string; amount: string } | null>(null);
  const [saved, setSaved] = useState("");
  const save = useMutation({
    mutationFn: () => api.setBudget(edit!.code, year, Number(edit!.amount)),
    onSuccess: () => { setSaved(`Budget for ${edit!.name} in ${year} saved.`); setEdit(null); qc.invalidateQueries({ queryKey: ["budgets"] }); },
  });
  const bdt = (n: number | null) => (n == null ? "—" : n.toLocaleString());
  return (
    <section aria-labelledby="budget-title">
      <h3 id="budget-title">Training budgets</h3>
      <div className="ui-toolbar">
        <label>Year<select value={year} onChange={(e) => { setEdit(null); setSaved(""); setYear(Number(e.target.value)); }}>
          {[year - 1, year, year + 1].map((y) => <option key={y} value={y}>{y}</option>)}</select></label>
      </div>
      {saved && <p className="ui-callout info" role="status">{saved}</p>}
      {rows.isPending ? <Loading /> : rows.isError ? <p className="error" role="alert">{errorText(rows.error)}</p> : rows.data.length === 0 ? <EmptyState title="No departments to budget for" /> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Department</th><th className="num">Budget (BDT)</th><th className="num">Committed</th><th className="num">Pending</th><th className="num">Remaining</th>{canEdit && <th><span className="sr-only">Actions</span></th>}</tr></thead>
          <tbody>{rows.data.map((b) => (
            <tr key={b.department_code}><td>{b.department}</td>
              <td className="num">{bdt(b.budget)}</td><td className="num">{bdt(b.committed)}</td><td className="num">{bdt(b.pending)}</td>
              <td className="num">{b.remaining != null && b.remaining < 0 ? <StatusBadge tone="bad">Over by {(-b.remaining).toLocaleString()}</StatusBadge> : bdt(b.remaining)}</td>
              {canEdit && <td className="actions"><button onClick={() => { save.reset(); setSaved(""); setEdit({ code: b.department_code, name: b.department, amount: String(b.budget ?? "") }); }}
                aria-label={`Set the budget for ${b.department}`}>Set budget</button></td>}
            </tr>
          ))}</tbody></table></div>
      )}
      {canEdit && (
        <Drawer open={!!edit} title={edit ? `Budget for ${edit.name}, ${year}` : ""} onClose={() => setEdit(null)}>
          {edit && (
            <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
              <label>Budget (BDT)<input type="number" min={0} required value={edit.amount} onChange={(e) => setEdit({ ...edit, amount: e.target.value })} /></label>
              <div className="buttons wide"><button className="primary" disabled={save.isPending}>Save the budget</button></div>
              {save.isError && <p className="error wide" role="alert">{errorText(save.error)}</p>}
            </form>
          )}
        </Drawer>
      )}
    </section>
  );
}
