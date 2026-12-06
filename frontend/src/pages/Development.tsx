import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { ApiError } from "../api";
import { errorText, isoDay } from "../format";
import type { Me } from "../types";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import StatusBadge, { Status } from "../components/ui/StatusBadge";

/** Skill gaps, mandatory training and PIPs for one person: yourself (no code), a report (manager) or anyone (HR). The server scopes every read. */
export function Development({ user, code, canPromote = false, department }: { user: Me; code?: string; canPromote?: boolean; department?: string | null }) {
  const can = (p: string) => user.permissions.includes(p);
  return (
    <>
      <Gaps code={code} />
      <Training code={code} manage={can("training.assign")} />
      <Plans code={code} canPropose={!!code && can("pip.propose")} />
      {code && canPromote && can("promotion.propose") && <Promote code={code} department={department ?? null} />}
    </>
  );
}

const hidden = (e: unknown) => e instanceof ApiError && (e.status === 404 || e.status === 403); // not someone the caller may look at

function Gaps({ code }: { code?: string }) {
  const q = useQuery({ queryKey: ["development", "gaps", code], queryFn: () => api.skillGaps(code), retry: false });
  if (q.isError) return hidden(q.error) ? null : <p className="error" role="alert">{errorText(q.error)}</p>;
  if (!q.data) return null;
  return (
    <section aria-labelledby="gaps-title">
      <h3 id="gaps-title">Skills for {q.data.designation}</h3>
      {q.data.gaps.length === 0 ? <EmptyState title="No skill gaps">All {q.data.required_skills} required skill(s) are at or above the level needed.</EmptyState> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Skill</th><th className="num">Needed</th><th className="num">Recorded</th><th className="num">Gap</th></tr></thead>
          <tbody>{q.data.gaps.map((g) => <tr key={g.skill}><td>{g.skill}</td><td className="num">{g.required}</td><td className="num">{g.current || <span className="muted">Not recorded</span>}</td><td className="num">{g.gap}</td></tr>)}</tbody></table></div>
      )}
    </section>
  );
}

function Training({ code, manage }: { code?: string; manage: boolean }) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["development", "training", code], queryFn: () => api.mandatoryTraining(code), retry: false });
  const recs = useQuery({ queryKey: ["development", "recs", code], queryFn: () => api.trainingRecommendations(code), retry: false });
  const done = useMutation({ mutationFn: (id: number) => api.completeTraining(id, isoDay(new Date())), onSuccess: () => qc.invalidateQueries({ queryKey: ["development"] }) });
  const [assigning, setAssigning] = useState(false);
  const [assigned, setAssigned] = useState("");
  if (q.isError) return hidden(q.error) ? null : <p className="error" role="alert">{errorText(q.error)}</p>;
  if (!q.data) return null;
  const canAssign = manage && !!code;
  return (
    <section aria-labelledby="training-title">
      <div className="row-head"><h3 id="training-title">Mandatory training not completed</h3>
        {canAssign && <button onClick={() => { setAssigned(""); setAssigning(true); }}>Assign a programme</button>}</div>
      {assigned && <p className="ui-callout info" role="status">{assigned}</p>}
      {done.isError && <p className="error" role="alert">{errorText(done.error)}</p>}
      {q.data.items.length === 0 ? <EmptyState title="Nothing outstanding" /> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Programme</th><th>Due</th><th>Status</th>{manage && <th><span className="sr-only">Actions</span></th>}</tr></thead>
          <tbody>{q.data.items.map((t) => (
            <tr key={t.record_id}><td>{t.programme}</td>
              <td><span className="badges"><span className="ui-num">{t.due_date}</span>{t.days_overdue > 0 && <StatusBadge tone="bad">{t.days_overdue} days overdue</StatusBadge>}</span></td>
              <td><Status value={t.status} /></td>
              {manage && <td className="actions"><button disabled={done.isPending} onClick={() => done.mutate(t.record_id)} aria-label={`Mark ${t.programme} completed today`}>Mark completed today</button></td>}</tr>
          ))}</tbody></table></div>
      )}
      {recs.data && recs.data.recommendations.length > 0 && (
        <div className="ui-callout info">
          <p>Suggested programmes for the skill gaps (suggestions only):</p>
          <ul>{recs.data.recommendations.map((r) => <li key={r.programme}>{r.programme} (<span className="ui-num">{r.duration_hours}</span> h): {r.why}</li>)}</ul>
        </div>
      )}
      {canAssign && code && (
        <Drawer open={assigning} title="Assign a programme" onClose={() => setAssigning(false)}>
          <Assign code={code} onAssigned={(p) => { setAssigning(false); setAssigned(`${p} assigned.`); }} />
        </Drawer>
      )}
    </section>
  );
}

function Assign({ code, onAssigned }: { code: string; onAssigned: (programme: string) => void }) {
  const qc = useQueryClient();
  const programmes = useQuery({ queryKey: ["training", "programmes"], queryFn: api.trainingProgrammes });
  const [f, setF] = useState({ programme: "", due: "" });
  const go = useMutation({ mutationFn: () => api.assignTraining(code, f.programme, f.due), onSuccess: () => { onAssigned(f.programme); setF({ programme: "", due: "" }); qc.invalidateQueries({ queryKey: ["development"] }); } });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
      <label className="wide">Programme<select required value={f.programme} onChange={(e) => setF({ ...f, programme: e.target.value })}>
        <option value="">Choose…</option>{programmes.data?.map((p) => <option key={p.name} value={p.name}>{p.name}{p.mandatory ? " (mandatory)" : ""}</option>)}</select></label>
      <label>Due<input required type="date" min={isoDay(new Date())} value={f.due} onChange={(e) => setF({ ...f, due: e.target.value })} /></label>
      <div className="buttons wide"><button className="primary" disabled={go.isPending}>Assign the programme</button></div>
      {go.isError && <p className="error wide" role="alert">{errorText(go.error)}</p>}
    </form>
  );
}

function Plans({ code, canPropose }: { code?: string; canPropose: boolean }) {
  const q = useQuery({ queryKey: ["development", "pips", code], queryFn: () => api.pips(code), retry: false });
  const [proposing, setProposing] = useState(false);
  const [sent, setSent] = useState("");
  if (q.isError) return hidden(q.error) ? null : <p className="error" role="alert">{errorText(q.error)}</p>;
  if (!q.data || (!q.data.active.length && !q.data.past.length)) return null;
  const canSend = canPropose && !!code && q.data.active.length > 0;
  return (
    <section aria-labelledby="pip-title">
      <div className="row-head"><h3 id="pip-title">Performance improvement plans</h3>
        {canSend && !sent && <button onClick={() => setProposing(true)}>Propose closing or extending</button>}</div>
      {sent && <p className="ui-callout info" role="status">{sent}</p>}
      <div className="table-wrap"><table className="grid"><thead><tr><th>From</th><th>To</th><th>Status</th><th>Reason</th></tr></thead>
        <tbody>{[...q.data.active, ...q.data.past].map((p) => (
          <tr key={p.started_on}><td className="ui-num">{p.started_on}</td>
            <td><span className="badges"><span className="ui-num">{p.ends_on}</span>{p.review_due && <StatusBadge tone="bad">Review due</StatusBadge>}</span></td>
            <td><Status value={p.status} /></td><td>{p.reason}</td></tr>
        ))}</tbody></table></div>
      {canSend && code && (
        <Drawer open={proposing} title="Propose a change to the PIP" onClose={() => setProposing(false)}>
          <ProposePip code={code} onSent={(id) => { setProposing(false); setSent(`Request #${id} is waiting for the HR manager.`); }} />
        </Drawer>
      )}
    </section>
  );
}

function ProposePip({ code, onSent }: { code: string; onSent: (approvalId: number) => void }) {
  const qc = useQueryClient();
  const [action, setAction] = useState<"complete" | "extend">("complete");
  const [end, setEnd] = useState("");
  const go = useMutation({ mutationFn: () => api.proposePip(code, action, action === "extend" ? end : undefined), onSuccess: (r) => { qc.invalidateQueries({ queryKey: ["approvals"] }); onSent(r.approval_id); } });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
      <label className="wide">Proposal<select value={action} onChange={(e) => setAction(e.target.value as "complete" | "extend")}><option value="complete">Close the PIP as completed</option><option value="extend">Extend it</option></select></label>
      {action === "extend" && <label>New end date<input required type="date" min={isoDay(new Date())} value={end} onChange={(e) => setEnd(e.target.value)} /></label>}
      <p className="ui-help wide">The HR manager decides. Nothing changes until it is approved.</p>
      <div className="buttons wide"><button className="primary" disabled={go.isPending || go.isSuccess}>Send to the HR manager</button></div>
      {go.isError && <p className="error wide" role="alert">{errorText(go.error)}</p>}
    </form>
  );
}

/** A proposal only: the HR manager approves it, and the pay change follows the salary rules. */
function Promote({ code, department }: { code: string; department: string | null }) {
  const lists = useQuery({ queryKey: ["masterdata"], queryFn: api.masterData });
  const qc = useQueryClient();
  const [f, setF] = useState({ designation: "", pct: 10, effective: "" });
  const [open, setOpen] = useState(false);
  const deptCode = lists.data?.departments.find((d) => d.name === department)?.code; // designations of the person's own department, plus company-wide ones
  const go = useMutation({ mutationFn: () => api.proposePromotion(code, f.designation, f.pct, f.effective), onSuccess: () => { setOpen(false); qc.invalidateQueries({ queryKey: ["approvals"] }); } });
  return (
    <section aria-labelledby="promote-title">
      <div className="row-head"><h3 id="promote-title">Promotion</h3>
        {!go.isSuccess && <button onClick={() => setOpen(true)}>Propose a promotion</button>}</div>
      {go.isSuccess ? <p className="ui-callout info" role="status">Request #{go.data.approval_id} is waiting for the HR manager. Nothing changes until it is approved.</p>
        : <p className="ui-help">A proposal only: the HR manager approves it, and the pay change follows the salary rules.</p>}
      <Drawer open={open} title="Propose a promotion" onClose={() => setOpen(false)}>
        <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
          <label className="wide">New designation<select required value={f.designation} onChange={(e) => setF({ ...f, designation: e.target.value })}>
            <option value="">Choose…</option>{lists.data?.designations.filter((d) => !department || !d.department_code || d.department_code === deptCode).map((d) => <option key={d.id} value={d.title}>{d.title}{d.department_code ? ` (${d.department_code})` : ""}</option>)}</select></label>
          <label>Pay increase (%)<input required type="number" min={1} max={100} value={f.pct} onChange={(e) => setF({ ...f, pct: Number(e.target.value) || 0 })} /></label>
          <label>From<input required type="date" value={f.effective} onChange={(e) => setF({ ...f, effective: e.target.value })} /></label>
          <div className="buttons wide"><button className="primary" disabled={go.isPending || go.isSuccess}>Send to the HR manager</button></div>
          {go.isError && <p className="error wide" role="alert">{errorText(go.error)}</p>}
        </form>
      </Drawer>
    </section>
  );
}
