import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { ApiError } from "../api";
import { errorText, humanize, isoDay } from "../format";
import type { Me } from "../types";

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
  if (q.isError) return hidden(q.error) ? null : <p className="error">{errorText(q.error)}</p>;
  if (!q.data) return null;
  return (
    <section>
      <h3>Skills for {q.data.designation}</h3>
      {q.data.gaps.length === 0 ? <p className="muted">All {q.data.required_skills} required skill(s) are at or above the level needed.</p> : (
        <table className="grid"><thead><tr><th>Skill</th><th>Needed</th><th>Recorded</th><th>Gap</th></tr></thead>
          <tbody>{q.data.gaps.map((g) => <tr key={g.skill}><td>{g.skill}</td><td>{g.required}</td><td>{g.current || "not recorded"}</td><td>{g.gap}</td></tr>)}</tbody></table>
      )}
    </section>
  );
}

function Training({ code, manage }: { code?: string; manage: boolean }) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["development", "training", code], queryFn: () => api.mandatoryTraining(code), retry: false });
  const recs = useQuery({ queryKey: ["development", "recs", code], queryFn: () => api.trainingRecommendations(code), retry: false });
  const done = useMutation({ mutationFn: (id: number) => api.completeTraining(id, isoDay(new Date())), onSuccess: () => qc.invalidateQueries({ queryKey: ["development"] }) });
  if (q.isError) return hidden(q.error) ? null : <p className="error">{errorText(q.error)}</p>;
  if (!q.data) return null;
  return (
    <section>
      <h3>Mandatory training not completed</h3>
      {q.data.items.length === 0 ? <p className="muted">Nothing outstanding.</p> : (
        <table className="grid"><thead><tr><th>Programme</th><th>Due</th><th>Status</th>{manage && <th></th>}</tr></thead>
          <tbody>{q.data.items.map((t) => (
            <tr key={t.record_id}><td>{t.programme}</td><td>{t.due_date}{t.days_overdue > 0 && <strong className="error"> · {t.days_overdue} days overdue</strong>}</td><td>{humanize(t.status)}</td>
              {manage && <td><button disabled={done.isPending} onClick={() => done.mutate(t.record_id)}>Mark completed today</button></td>}</tr>
          ))}</tbody></table>
      )}
      {done.isError && <p className="error">{errorText(done.error)}</p>}
      {recs.data && recs.data.recommendations.length > 0 && (
        <>
          <p>Suggested programmes for the skill gaps (suggestions only):</p>
          <ul>{recs.data.recommendations.map((r) => <li key={r.programme}>{r.programme} ({r.duration_hours} h): {r.why}</li>)}</ul>
        </>
      )}
      {manage && code && <Assign code={code} />}
    </section>
  );
}

function Assign({ code }: { code: string }) {
  const qc = useQueryClient();
  const programmes = useQuery({ queryKey: ["training", "programmes"], queryFn: api.trainingProgrammes });
  const [f, setF] = useState({ programme: "", due: "" });
  const go = useMutation({ mutationFn: () => api.assignTraining(code, f.programme, f.due), onSuccess: () => { setF({ programme: "", due: "" }); qc.invalidateQueries({ queryKey: ["development"] }); } });
  return (
    <form className="inline-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
      <label>Assign a programme<select required value={f.programme} onChange={(e) => setF({ ...f, programme: e.target.value })}>
        <option value="">Choose…</option>{programmes.data?.map((p) => <option key={p.name} value={p.name}>{p.name}{p.mandatory ? " (mandatory)" : ""}</option>)}</select></label>
      <label>Due<input required type="date" min={isoDay(new Date())} value={f.due} onChange={(e) => setF({ ...f, due: e.target.value })} /></label>
      <button disabled={go.isPending}>Assign</button>
      {go.isError && <p className="error">{errorText(go.error)}</p>}
      {go.isSuccess && <span role="status"> Assigned.</span>}
    </form>
  );
}

function Plans({ code, canPropose }: { code?: string; canPropose: boolean }) {
  const q = useQuery({ queryKey: ["development", "pips", code], queryFn: () => api.pips(code), retry: false });
  if (q.isError) return hidden(q.error) ? null : <p className="error">{errorText(q.error)}</p>;
  if (!q.data || (!q.data.active.length && !q.data.past.length)) return null;
  return (
    <section>
      <h3>Performance improvement plans</h3>
      <table className="grid"><thead><tr><th>From</th><th>To</th><th>Status</th><th>Reason</th></tr></thead>
        <tbody>{[...q.data.active, ...q.data.past].map((p) => (
          <tr key={p.started_on}><td>{p.started_on}</td><td>{p.ends_on}{p.review_due && <strong className="error"> · review due</strong>}</td><td>{humanize(p.status)}</td><td>{p.reason}</td></tr>
        ))}</tbody></table>
      {canPropose && code && q.data.active.length > 0 && <ProposePip code={code} />}
    </section>
  );
}

function ProposePip({ code }: { code: string }) {
  const qc = useQueryClient();
  const [action, setAction] = useState<"complete" | "extend">("complete");
  const [end, setEnd] = useState("");
  const go = useMutation({ mutationFn: () => api.proposePip(code, action, action === "extend" ? end : undefined), onSuccess: () => qc.invalidateQueries({ queryKey: ["approvals"] }) });
  return (
    <form className="inline-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
      <label>Propose<select value={action} onChange={(e) => setAction(e.target.value as "complete" | "extend")}><option value="complete">Close the PIP as completed</option><option value="extend">Extend it</option></select></label>
      {action === "extend" && <label>New end date<input required type="date" min={isoDay(new Date())} value={end} onChange={(e) => setEnd(e.target.value)} /></label>}
      <button disabled={go.isPending || go.isSuccess}>Send to the HR manager</button>
      {go.isError && <p className="error">{errorText(go.error)}</p>}
      {go.isSuccess && <span role="status"> Request #{go.data.approval_id} is waiting for the HR manager.</span>}
    </form>
  );
}

/** A proposal only: the HR manager approves it, and the pay change follows the salary rules. */
function Promote({ code, department }: { code: string; department: string | null }) {
  const lists = useQuery({ queryKey: ["masterdata"], queryFn: api.masterData });
  const qc = useQueryClient();
  const [f, setF] = useState({ designation: "", pct: 10, effective: "" });
  const deptCode = lists.data?.departments.find((d) => d.name === department)?.code; // designations of the person's own department, plus company-wide ones
  const go = useMutation({ mutationFn: () => api.proposePromotion(code, f.designation, f.pct, f.effective), onSuccess: () => qc.invalidateQueries({ queryKey: ["approvals"] }) });
  return (
    <section>
      <h3>Propose a promotion</h3>
      <form className="inline-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
        <label>New designation<select required value={f.designation} onChange={(e) => setF({ ...f, designation: e.target.value })}>
          <option value="">Choose…</option>{lists.data?.designations.filter((d) => !department || !d.department_code || d.department_code === deptCode).map((d) => <option key={d.id} value={d.title}>{d.title}{d.department_code ? ` (${d.department_code})` : ""}</option>)}</select></label>
        <label>Pay increase (%)<input required type="number" min={1} max={100} value={f.pct} onChange={(e) => setF({ ...f, pct: Number(e.target.value) || 0 })} /></label>
        <label>From<input required type="date" value={f.effective} onChange={(e) => setF({ ...f, effective: e.target.value })} /></label>
        <button disabled={go.isPending || go.isSuccess}>Send to the HR manager</button>
      </form>
      {go.isError && <p className="error">{errorText(go.error)}</p>}
      {go.isSuccess && <p role="status">Request #{go.data.approval_id} is waiting for the HR manager. Nothing changes until it is approved.</p>}
    </section>
  );
}
