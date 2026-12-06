import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize, isoDay } from "../format";
import type { Me, PlanIn, PlanKind } from "../types";
import { ClaimTable, EnrolmentTable, money, planTerms } from "./BenefitsPage";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";
import Drawer from "../components/ui/Drawer";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

/** HR: verify dependants, see everyone's claims, loans and plan enrolments; the HR manager also runs the plans and the enrolment window.
 *  Claims, loans and enrolment changes are approved on the Approvals page. */
export default function BenefitsAdminPage({ user }: { user: Me }) {
  const plans = user.permissions.includes("payroll.policy");
  const waiting = useQuery({ queryKey: ["benefits", "dependants", "pending"], queryFn: api.pendingDependants });
  const tabs: Tab[] = [
    { id: "dependants", label: waiting.data?.length ? `Dependants to verify (${waiting.data.length})` : "Dependants to verify" },
    { id: "claims", label: "Claims" }, { id: "loans", label: "Loans" }, { id: "enrolments", label: "Enrolments" },
    ...(plans ? [{ id: "plans", label: "Plans and window" }] : []),
  ];
  const [tab, setTab] = useTab(tabs.map((t) => t.id));
  return (
    <div className="page">
      <PageHeader title="Claims, loans and plans" description="Claims, loans and benefit plan changes are approved or rejected on the Approvals page; this page lists them." />
      <Tabs tabs={tabs} active={tab} onChange={setTab} label="Benefit lists">
        {tab === "dependants" && <DependantsWaiting />}
        {tab === "claims" && <AllClaims />}
        {tab === "loans" && <AllLoans />}
        {tab === "enrolments" && <AllEnrolments />}
        {tab === "plans" && <PlansAdmin />}
      </Tabs>
    </div>
  );
}

function DependantsWaiting() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["benefits", "dependants", "pending"], queryFn: api.pendingDependants });
  const verify = useMutation({
    mutationFn: ({ id, ok }: { id: number; ok: boolean }) => api.verifyDependant(id, ok),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["benefits"] }),
  });
  return (
    <section>
      <h3 className="sr-only">Dependants waiting</h3>
      <p className="muted">Check the marriage or birth certificate outside the system, then verify. Only verified dependants can be on a medical claim.</p>
      {verify.isError && <p className="error">{errorText(verify.error)}</p>}
      {q.isPending ? <Loading /> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <EmptyState title="No dependants wait for verification" /> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Employee</th><th>Name</th><th>Relation</th><th>Born</th><th></th></tr></thead>
          <tbody>{q.data.map((x) => (
            <tr key={x.id}><td>{x.employee_code} <span className="muted">{x.employee_name}</span></td><td>{x.full_name}</td><td>{humanize(x.relation)}</td><td>{x.birth_date}</td>
              <td><button disabled={verify.isPending} onClick={() => verify.mutate({ id: x.id, ok: true })}>Verify</button>
                <button disabled={verify.isPending} onClick={() => verify.mutate({ id: x.id, ok: false })}>Reject</button></td></tr>))}</tbody></table></div>
      )}
    </section>
  );
}

function AllClaims() {
  const [status, setStatus] = useState("pending");
  const q = useQuery({ queryKey: ["benefits", "claims", status], queryFn: () => api.claims(status) });
  return (
    <section>
      <h3>Claims</h3>
      <label className="inline">Show<select value={status} onChange={(e) => setStatus(e.target.value)}>
        <option value="">All</option>{["pending", "approved", "rejected", "cancelled", "expired"].map((s) => <option key={s} value={s}>{humanize(s)}</option>)}</select></label>
      {q.isPending ? <Loading /> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <EmptyState title="No claims." /> : <ClaimTable rows={q.data} />}
    </section>
  );
}

function AllLoans() {
  const q = useQuery({ queryKey: ["loans", "all"], queryFn: api.loans });
  return (
    <section>
      <h3>Loans</h3>
      {q.isPending ? <Loading /> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <EmptyState title="No loans." /> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Employee</th><th className="num">Amount (BDT)</th><th>Months</th><th className="num">Instalment</th><th>Reason</th><th>Status</th><th className="num">Repaid</th><th className="num">Left</th></tr></thead>
          <tbody>{q.data.map((l) => (
            <tr key={l.id}><td>{l.employee_code} <span className="muted">{l.employee_name}</span></td><td className="num">{money(l.amount)}</td><td>{l.months}</td><td className="num">{money(l.instalment)}</td>
              <td>{l.reason}</td><td><Status value={l.status} /></td><td className="num">{money(l.repaid)}</td><td className="num">{money(l.remaining)}</td></tr>))}</tbody></table></div>
      )}
    </section>
  );
}

const blankPlan: PlanIn = { name: "", kind: "health", employee_share: 0, allowance: 0, description: "" };

/** HR manager: plans are never edited, only closed and replaced, so any past month can be worked out again. */
function PlansAdmin() {
  const qc = useQueryClient();
  const refresh = () => qc.invalidateQueries({ queryKey: ["benefits"] });
  const all = useQuery({ queryKey: ["benefits", "plans", "all"], queryFn: api.benefitPlans });
  const wins = useQuery({ queryKey: ["benefits", "windows"], queryFn: api.benefitWindows });
  const [f, setF] = useState(blankPlan);
  const [adding, setAdding] = useState(false);
  const [win, setWin] = useState({ opens_on: "", closes_on: "" });
  const add = useMutation({ mutationFn: () => api.addPlan({ ...f, name: f.name.trim(), description: f.description.trim() }), onSuccess: () => { setF(blankPlan); setAdding(false); refresh(); } });
  const close = useMutation({ mutationFn: api.closePlan, onSuccess: refresh });
  const open = useMutation({ mutationFn: () => api.openWindow(win.opens_on, win.closes_on), onSuccess: () => { setWin({ opens_on: "", closes_on: "" }); refresh(); } });
  const endWin = useMutation({ mutationFn: api.closeWindow, onSuccess: refresh });
  return (
    <>
    <section aria-labelledby="plans-title">
      <div className="row-head"><h3 id="plans-title">Benefit plans</h3><button className="primary" onClick={() => { add.reset(); setAdding(true); }}>Add a plan</button></div>
      {add.isSuccess && <p className="ui-callout info" role="status">Plan added.</p>}
      {close.isError && <p className="error" role="alert">{errorText(close.error)}</p>}
      {close.isSuccess && <p role="status">Plan closed; cover ended for {close.data.people_ended} people.</p>}
      {all.isPending ? <Loading /> : all.isError ? <p className="error" role="alert">{errorText(all.error)}</p> : all.data.length === 0 ? <EmptyState title="No plans yet" action={<button onClick={() => setAdding(true)}>Add a plan</button>} /> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Plan</th><th>Kind</th><th>Monthly</th><th>About</th><th>Status</th><th><span className="sr-only">Actions</span></th></tr></thead>
          <tbody>{all.data.map((p) => (
            <tr key={p.id}><td>{p.name}</td><td>{humanize(p.kind)}</td><td>{planTerms(p)}</td><td>{p.description}</td><td><StatusBadge tone={p.active ? "good" : "neutral"}>{p.active ? "Open" : "Closed"}</StatusBadge></td>
              <td className="actions">{p.active && <button disabled={close.isPending} onClick={() => window.confirm(`Close "${p.name}"? No one can join it, cover ends before the next open payroll month and pending changes are cancelled.`) && close.mutate(p.id)}>Close</button>}</td></tr>))}</tbody></table></div>
      )}
    </section>
    <section aria-labelledby="window-title">
      <h3 id="window-title">Enrolment window</h3>
      <p className="muted">Inside a window people enrol, change or leave at once; outside it they need a life event and your approval. A window lasts at most 62 days.</p>
      {endWin.isError && <p className="error">{errorText(endWin.error)}</p>}
      {wins.isPending ? <Loading /> : wins.isError ? <p className="error">{errorText(wins.error)}</p> : wins.data.length === 0 ? <EmptyState title="No window is open or scheduled." /> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Opens</th><th>Closes</th><th>Status</th><th></th></tr></thead>
          <tbody>{wins.data.map((x) => (
            <tr key={x.id}><td>{x.opens_on}</td><td>{x.closes_on}</td><td><StatusBadge tone={x.open_now ? "good" : "neutral"}>{x.open_now ? "Open now" : "Scheduled"}</StatusBadge></td>
              <td><button disabled={endWin.isPending} onClick={() => window.confirm(x.open_now ? "Close this window now? Changes from today need a life event and your approval."
                : "Cancel this scheduled window?") && endWin.mutate(x.id)}>{x.open_now ? "Close now" : "Cancel"}</button></td></tr>))}</tbody></table></div>
      )}
      <form className="form" onSubmit={(e) => { e.preventDefault(); open.mutate(); }}>
        <label>Opens<input type="date" required value={win.opens_on} onChange={(e) => { open.reset(); setWin({ ...win, opens_on: e.target.value }); }} /></label>
        <label>Closes<input type="date" required min={win.opens_on || isoDay(new Date())} value={win.closes_on} onChange={(e) => setWin({ ...win, closes_on: e.target.value })} /></label>
        <div className="buttons"><button className="primary" disabled={open.isPending}>Open window</button></div>
        {open.isError && <p className="error wide">{errorText(open.error)}</p>}
        {open.isSuccess && <p className="wide" role="status">Window set: {open.data.opens_on} to {open.data.closes_on}.</p>}
      </form>
    </section>
      <Drawer open={adding} title="Add a plan" onClose={() => setAdding(false)}>
      <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); add.mutate(); }}>
        <label>Name<input required minLength={3} maxLength={80} value={f.name} onChange={(e) => { add.reset(); setF({ ...f, name: e.target.value }); }} /></label>
        <label>Kind<select value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value as PlanKind, employee_share: 0, allowance: 0 })}>
          <option value="health">Health insurance (employee and verified dependants)</option><option value="life">Life insurance (employee, with nominees)</option>
          <option value="allowance">Allowance (fixed monthly, taxable)</option></select></label>
        {f.kind === "allowance"
          ? <label>Allowance (BDT a month)<input type="number" required min={1} max={1_000_000} step={1} value={f.allowance || ""} onChange={(e) => setF({ ...f, allowance: Math.trunc(Number(e.target.value)) })} /></label>
          : <label>Employee share (BDT a month per person covered, 0 if the company pays)<input type="number" required min={0} max={1_000_000} step={1} value={f.employee_share}
              onChange={(e) => setF({ ...f, employee_share: Math.trunc(Number(e.target.value)) })} /></label>}
        <label className="wide">Description<input maxLength={300} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></label>
        <div className="buttons"><button className="primary" disabled={add.isPending}>Add plan</button></div>
        {add.isError && <p className="error wide">{errorText(add.error)}</p>}
      </form>
      </Drawer>
    </>
  );
}

/** Who is in which plan or waiting: counts only; dependants and nominees stay with the person. */
function AllEnrolments() {
  const [planId, setPlanId] = useState(0);
  const q = useQuery({ queryKey: ["benefits", "enrolments", planId], queryFn: () => api.enrolments(planId || undefined) });
  const all = useQuery({ queryKey: ["benefits", "plans", "all"], queryFn: api.benefitPlans });
  return (
    <section>
      <h3>Plan enrolments</h3>
      {all.data && all.data.length > 0 && <label>Plan<select value={planId} onChange={(e) => setPlanId(Number(e.target.value))}>
        <option value={0}>All plans</option>{all.data.map((p) => <option key={p.id} value={p.id}>{p.name}{p.active ? "" : " (closed)"}</option>)}</select></label>}
      {q.isPending ? <Loading /> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <EmptyState title="No one is enrolled." /> : <EnrolmentTable rows={q.data} />}
    </section>
  );
}
