import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Me, ReviewCycle, ReviewCycleIn } from "../types";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";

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
  const [drawer, setDrawer] = useState<"new" | ReviewCycle | null>(null);
  const [done, setDone] = useState("");
  const step = useMutation({
    mutationFn: ({ code, s }: { code: string; s: "open" | "calibration" | "close" }) => api.cycleStep(code, s),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["reviews"] }),
  });
  const actions = (c: ReviewCycle): ["open" | "calibration" | "close", string][] =>
    c.status === "draft" ? [["open", "Open"]] : !calibrator ? [] : c.status === "open" ? [["calibration", "Start calibration"]] : c.status === "calibration" ? [["close", "Close cycle"]] : [];
  const finish = (msg: string) => { setDrawer(null); setDone(msg); };

  if (open) return <div className="page"><Detail code={open} onBack={() => setOpen(null)} /></div>;
  return (
    <div className="page">
      <PageHeader title="Review cycles" description="Create a cycle as a draft, open it for everyone, then calibrate and close it."
        actions={<button className="primary" onClick={() => { setDone(""); setDrawer("new"); }}>Create a cycle</button>} />
      {done && <p className="ui-callout info" role="status">{done}</p>}
      {step.isError && <p className="error" role="alert">{errorText(step.error)}</p>}
      {cycles.isPending ? <Loading /> : cycles.isError ? <p className="error" role="alert">{errorText(cycles.error)}</p> : cycles.data.length === 0
        ? <EmptyState title="No review cycles yet" action={<button className="primary" onClick={() => setDrawer("new")}>Create a cycle</button>} /> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Cycle</th><th>Period</th><th>Status</th><th className="num">Self sent</th><th className="num">Manager sent</th><th className="num">Final set</th><th><span className="sr-only">Actions</span></th></tr></thead>
          <tbody>{cycles.data.map((c) => (
            <tr key={c.code}>
              <td><button className="link" onClick={() => setOpen(c.code)}>{c.name}</button> <span className="muted ui-num">{c.code}</span></td>
              <td className="ui-num">{c.period_start} to {c.period_end}</td><td><Status value={c.status} /></td>
              <td className="num">{c.self_done}/{c.forms}</td><td className="num">{c.manager_done}/{c.forms}</td><td className="num">{c.calibrated}/{c.forms}</td>
              <td className="actions"><span className="row-actions">
                {actions(c).map(([s, label]) => <button key={s} disabled={step.isPending} onClick={() => (!CONFIRM[s] || window.confirm(CONFIRM[s])) && step.mutate({ code: c.code, s })}
                  aria-label={`${label} ${c.name}`}>{label}</button>)}
                {c.status === "draft" && <button onClick={() => { setDone(""); setDrawer(c); }} aria-label={`Edit the draft ${c.name}`}>Edit draft</button>}
              </span></td>
            </tr>
          ))}</tbody></table></div>
      )}
      <Drawer open={drawer === "new"} title="Create a review cycle" onClose={() => setDrawer(null)}>
        <NewCycle onCreated={(code) => finish(`Draft ${code} created. Open it when the dates are right.`)} />
      </Drawer>
      <Drawer open={!!drawer && drawer !== "new"} title={drawer && drawer !== "new" ? `Edit the draft ${drawer.code}` : ""} onClose={() => setDrawer(null)}>
        {drawer && drawer !== "new" && <EditDraft key={drawer.code} c={drawer} onDone={finish} />}
      </Drawer>
    </div>
  );
}

function Detail({ code, onBack }: { code: string; onBack: () => void }) {
  const q = useQuery({ queryKey: ["reviews", "cycle", code], queryFn: () => api.cycleDetail(code) });
  const back = <button className="link ui-back" onClick={onBack}>‹ All cycles</button>;
  if (q.isPending) return <>{back}<Loading /></>;
  if (q.isError) return <>{back}<p className="error" role="alert">{errorText(q.error)}</p></>;
  const d = q.data;
  return (
    <>
      {back}
      <PageHeader title={d.name} meta={<><Status value={d.status} /><span className="ui-num">{d.code}</span><span className="ui-num">{d.period_start} to {d.period_end}</span></>} />
      <section aria-labelledby="spread-title">
        <h3 id="spread-title">Rating spread</h3>
        <div className="table-wrap"><table className="grid"><thead><tr><th>Rating</th>{["1", "2", "3", "4", "5"].map((n) => <th key={n} className="num">{n}</th>)}</tr></thead>
          <tbody>{(["manager_rating", "final_rating"] as const).map((k) => (
            <tr key={k}><td>{humanize(k)}</td>{["1", "2", "3", "4", "5"].map((n) => <td key={n} className="num">{d.rating_spread[k][n]}</td>)}</tr>
          ))}</tbody></table></div>
        <p className="ui-help">People's ratings, not a quota: calibration checks that managers rate on the same standard.</p>
      </section>
      <section aria-labelledby="forms-title">
        <h3 id="forms-title">Reviews</h3>
        {d.forms.length === 0 ? <EmptyState title="No reviews in this cycle" /> : (
          <div className="table-wrap"><table className="grid"><thead><tr><th>Person</th><th>Department</th><th>Reviewer</th><th>Status</th><th className="num">Self</th><th className="num">Manager</th><th className="num">Final</th></tr></thead>
            <tbody>{d.forms.map((f) => (
              <tr key={f.id}><td><span className="badges"><Link to={f.own ? "/reviews" : `/reviews/forms/${f.id}`}>{f.full_name}</Link> <span className="muted ui-num">{f.code}</span>
                {f.emp_status !== "active" && f.emp_status !== "probation" && <StatusBadge>{humanize(f.emp_status)}</StatusBadge>}</span></td>
                <td>{f.dept ?? "—"}</td><td>{f.manager ?? "—"}</td><td><Status value={f.status} /></td>
                <td className="num">{f.self_rating ?? "—"}</td><td className="num">{f.manager_rating ?? "—"}</td><td className="num">{f.final_rating ?? "—"}</td></tr>
            ))}</tbody></table></div>
        )}
      </section>
    </>
  );
}

function NewCycle({ onCreated }: { onCreated: (code: string) => void }) {
  const qc = useQueryClient();
  const [f, setF] = useState<ReviewCycleIn>({ code: "", name: "", period_start: "", period_end: "", self_due: "", manager_due: "" });
  const save = useMutation({
    mutationFn: () => api.createCycle({ ...f, code: f.code.trim().toUpperCase(), name: f.name.trim() }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["reviews"] }); onCreated(f.code.trim().toUpperCase()); setF({ code: "", name: "", period_start: "", period_end: "", self_due: "", manager_due: "" }); },
  });
  const date = (k: keyof ReviewCycleIn, label: string) => (
    <label>{label}<input required type="date" value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></label>
  );
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
      <label>Code<input required pattern="[0-9]{4}-[A-Za-z0-9]{2,8}" placeholder="2027-H1" value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} /></label>
      <label>Name<input required minLength={3} maxLength={80} placeholder="Mid-year review 2027" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
      {date("period_start", "Period from")}{date("period_end", "Period to")}{date("self_due", "Self reviews due")}{date("manager_due", "Manager reviews due")}
      <p className="ui-help wide">Created as a draft. Opening it creates a review for every current employee, with their manager today as reviewer, and notifies them.</p>
      <div className="buttons wide"><button className="primary" disabled={save.isPending}>Create the draft</button></div>
      {save.isError && <p className="error wide" role="alert">{errorText(save.error)}</p>}
    </form>
  );
}

/** Correct a draft's name and dates, or delete it. An opened cycle keeps its dates. */
function EditDraft({ c, onDone }: { c: ReviewCycle; onDone: (msg: string) => void }) {
  const qc = useQueryClient();
  const [f, setF] = useState({ name: c.name, period_start: c.period_start, period_end: c.period_end, self_due: c.self_due, manager_due: c.manager_due });
  const done = () => qc.invalidateQueries({ queryKey: ["reviews"] });
  const save = useMutation({ mutationFn: () => api.updateCycle(c.code, f), onSuccess: () => { done(); onDone(`Draft ${c.code} saved.`); } });
  const drop = useMutation({ mutationFn: () => api.deleteCycle(c.code), onSuccess: () => { done(); onDone(`Draft ${c.code} deleted.`); } });
  const date = (k: keyof typeof f, label: string) => <label>{label}<input required type="date" value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} /></label>;
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
      <label className="wide">Name<input required minLength={3} maxLength={80} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
      {date("period_start", "Period from")}{date("period_end", "Period to")}{date("self_due", "Self reviews due")}{date("manager_due", "Manager reviews due")}
      <div className="buttons wide"><button className="primary" disabled={save.isPending}>Save the draft</button>
        <button type="button" disabled={drop.isPending} onClick={() => window.confirm(`Delete the draft ${c.code}?`) && drop.mutate()}>Delete the draft</button></div>
      {(save.error ?? drop.error) && <p className="error wide" role="alert">{errorText(save.error ?? drop.error)}</p>}
    </form>
  );
}
