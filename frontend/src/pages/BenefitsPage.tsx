import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import * as api from "../api";
import { approverText, errorText, humanize, isoDay, receiptProblem } from "../format";
import type { Claim, Dependant, Enrolment, MyBenefits, Nominee, Plan } from "../types";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";
import Drawer from "../components/ui/Drawer";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

export const money = (n: number) => n.toLocaleString("en-BD");

/** Own dependants, expense and medical claims, and salary loans. */
const TABS: Tab[] = [{ id: "claims", label: "Claims" }, { id: "plans", label: "Plans" }, { id: "loans", label: "Salary loans" }, { id: "dependants", label: "Dependants" }];

export default function BenefitsPage() {
  const q = useQuery({ queryKey: ["benefits", "me"], queryFn: api.myBenefits });
  const [tab, setTab] = useTab(TABS.map((t) => t.id));
  return (
    <div className="page">
      <PageHeader title="Benefits" description="Claim expenses and medical costs, choose benefit plans, ask for a salary loan and keep your dependants up to date." />
      <Tabs tabs={TABS} active={tab} onChange={setTab} label="Benefit sections">
        {tab === "loans" ? <Loans /> : q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p> : <>
          {tab === "claims" && <Claims d={q.data} />}
          {tab === "plans" && <Plans dependants={q.data.dependants} />}
          {tab === "dependants" && <Dependants d={q.data} />}
        </>}
      </Tabs>
    </div>
  );
}

/** A section's title with its main action on the right. */
function Head({ title, action }: { title: string; action?: ReactNode }) {
  return <div className="row-head"><h3>{title}</h3>{action}</div>;
}

function Dependants({ d }: { d: MyBenefits }) {
  const qc = useQueryClient();
  const refresh = () => qc.invalidateQueries({ queryKey: ["benefits"] });
  const [f, setF] = useState({ full_name: "", relation: "spouse" as "spouse" | "child", birth_date: "" });
  const add = useMutation({
    mutationFn: () => api.addDependant({ ...f, full_name: f.full_name.trim() }),
    onSuccess: () => { setF({ full_name: "", relation: "spouse", birth_date: "" }); setOpen(false); refresh(); },
  });
  const remove = useMutation({ mutationFn: api.removeDependant, onSuccess: refresh });
  const [open, setOpen] = useState(false);
  return (
    <section>
      <Head title="Dependants" action={<button className="primary" onClick={() => { add.reset(); setOpen(true); }}>Add a dependant</button>} />
      <p className="muted">Your spouse and children. HR checks the marriage or birth certificate before a dependant can be on a medical claim.</p>
      {add.isSuccess && <p className="ui-callout info" role="status">Added. HR will verify it.</p>}
      <Drawer open={open} title="Add a dependant" onClose={() => setOpen(false)}>
      <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); add.mutate(); }}>
        <label>Full name<input required minLength={2} maxLength={120} value={f.full_name} onChange={(e) => { add.reset(); setF({ ...f, full_name: e.target.value }); }} /></label>
        <label>Relation<select value={f.relation} onChange={(e) => setF({ ...f, relation: e.target.value as "spouse" | "child" })}>
          <option value="spouse">Spouse</option><option value="child">Child</option></select></label>
        <label>Date of birth<input type="date" required max={isoDay(new Date())} value={f.birth_date} onChange={(e) => setF({ ...f, birth_date: e.target.value })} /></label>
        <div className="buttons"><button className="primary" disabled={add.isPending}>Add dependant</button></div>
        {add.isError && <p className="error wide">{errorText(add.error)}</p>}
      </form>
      </Drawer>
      {remove.isError && <p className="error">{errorText(remove.error)}</p>}
      {d.dependants.length === 0 ? <EmptyState title="No dependants added">Add your spouse or children to cover them on medical claims and health plans.</EmptyState> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Name</th><th>Relation</th><th>Born</th><th>Status</th><th><span className="sr-only">Actions</span></th></tr></thead>
          <tbody>{d.dependants.map((x) => (
            <tr key={x.id}><td>{x.full_name}</td><td>{humanize(x.relation)}</td><td>{x.birth_date}</td><td><Status value={x.status} /></td>
              <td className="actions"><button disabled={remove.isPending} onClick={() => remove.mutate(x.id)}>Remove</button></td></tr>))}</tbody></table></div>
      )}
    </section>
  );
}

/** Why a life plan's nominees would be refused (1 to 5, each named with a whole share 1-100, shares adding up to 100), or null. The server checks again. */
export function nomineeProblem(rows: Nominee[]): string | null {
  if (rows.length < 1 || rows.length > 5) return "Name 1 to 5 nominees.";
  if (rows.some((n) => n.name.trim().length < 2 || n.relation.trim().length < 2 || !Number.isInteger(n.share) || n.share < 1 || n.share > 100))
    return "Each nominee needs a name, a relation and a whole-number share from 1 to 100.";
  const total = rows.reduce((t, n) => t + n.share, 0);
  return total === 100 ? null : `The shares add up to ${total}, not 100.`;
}

/** What a plan costs or pays a month, as the plan list shows it. */
export const planTerms = (p: Plan) => p.kind === "allowance" ? `${money(p.allowance)} BDT a month allowance (taxable)`
  : p.employee_share ? `${money(p.employee_share)} BDT a month per person covered` : "The company pays";

const firstNominee = (): Nominee => ({ name: "", relation: "", share: 100 });

/** Health and life insurance and allowance schemes: join, change cover, leave. Outside the enrolment window a change needs a life event and HR's approval. */
function Plans({ dependants }: { dependants: Dependant[] }) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["benefits", "plans", "me"], queryFn: api.myPlans });
  const refresh = () => qc.invalidateQueries({ queryKey: ["benefits"] });
  const [planId, setPlanId] = useState("");
  const [deps, setDeps] = useState<number[]>([]);
  const [noms, setNoms] = useState<Nominee[]>([firstNominee()]);
  const [note, setNote] = useState("");
  const [open, setOpen] = useState(false);
  const verified = dependants.filter((x) => x.status === "verified");
  const d = q.data;
  const plan = d?.plans.find((p) => String(p.id) === planId) ?? d?.plans[0];
  const current = (id: number) => d?.enrolments.find((e) => e.plan_id === id && e.status === "active");
  const waiting = (id: number) => d?.enrolments.some((e) => e.plan_id === id && e.status === "pending");
  const lifeEvent = () => (d?.window ? null : note.trim() || null);
  const cur = plan ? current(plan.id) : undefined;
  // "Change cover" starts from the current cover, so submitting it unchanged keeps the dependants and nominees already covered
  useEffect(() => {
    setDeps((cur?.dependant_ids ?? []).filter((id) => verified.some((x) => x.id === id)));
    setNoms(cur?.nominees?.length ? cur.nominees : [firstNominee()]);
  }, [plan?.id, cur?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const go = useMutation({
    mutationFn: () => {
      const bad = plan?.kind === "life" ? nomineeProblem(noms) : null;
      if (bad) throw new Error(bad);
      return api.enrol({ plan_id: plan!.id, dependant_ids: plan!.kind === "health" ? deps : [],
        nominees: plan!.kind === "life" ? noms.map((n) => ({ ...n, name: n.name.trim(), relation: n.relation.trim() })) : [], life_event: lifeEvent() });
    },
    onSuccess: () => { setNote(""); refresh(); },
    onError: refresh,  // the window may have closed meanwhile: the life-event field then appears
  });
  const leave = useMutation({ mutationFn: (id: number) => api.leavePlan(id, lifeEvent()), onSuccess: () => { setNote(""); refresh(); }, onError: refresh });
  const cancel = useMutation({ mutationFn: api.cancelEnrolment, onSuccess: refresh });
  if (!d) return q.isError ? <p className="error">{errorText(q.error)}</p> : null;
  const sent = go.data ?? leave.data, err = go.error ?? leave.error;
  const setNom = (i: number, v: Partial<Nominee>) => { go.reset(); setNoms(noms.map((n, j) => (j === i ? { ...n, ...v } : n))); };
  const choose = (id?: number) => { go.reset(); leave.reset(); if (id) setPlanId(String(id)); setOpen(true); };
  return (
    <section>
      <Head title="Benefit plans" action={d.plans.length > 0 && <button className="primary" onClick={() => choose()}>Enrol or change cover</button>} />
      <p className="muted">{d.window ? <>The enrolment window is open until {d.window.closes_on}: enrol, change or leave a plan at once.</>
        : <>The enrolment window is closed. To enrol, change cover or leave, say which life event allows it (marriage, a birth, …); the HR manager approves.
          {d.new_joiner_until && <> As a new joiner you can enrol without one until {d.new_joiner_until}.</>}</>}
        {" "}Cover starts from the next open payroll month.</p>
      {d.plans.length === 0 ? <EmptyState title="The company offers no benefit plans" /> : (
        <>
          <div className="table-wrap"><table className="grid"><thead><tr><th>Plan</th><th>Kind</th><th>Monthly</th><th>About</th><th>You</th><th><span className="sr-only">Actions</span></th></tr></thead>
            <tbody>{d.plans.map((p) => (
              <tr key={p.id}><td>{p.name}</td><td>{humanize(p.kind)}</td><td>{planTerms(p)}</td><td>{p.description}</td>
                <td>{waiting(p.id) ? <StatusBadge tone="warn">Change waiting</StatusBadge> : current(p.id) ? <StatusBadge tone="good">Covered</StatusBadge> : ""}</td>
                <td className="actions"><button onClick={() => choose(p.id)} aria-label={`${current(p.id) ? "Change cover for" : "Enrol in"} ${p.name}`}>{current(p.id) ? "Change" : "Enrol"}</button></td></tr>))}</tbody></table></div>
          <Drawer open={open} title={plan ? plan.name : "Benefit plan"} onClose={() => setOpen(false)}>
          <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); leave.reset(); go.mutate(); }}>
            <label>Plan<select value={plan?.id ?? ""} onChange={(e) => { go.reset(); setPlanId(e.target.value); }}>
              {d.plans.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
            {plan?.kind === "health" && (
              <fieldset className="wide"><legend>Dependants to cover (verified only)</legend>
                {verified.length === 0 ? <EmptyState title="None verified yet: add them on the Dependants tab and wait for HR to verify them." />
                  : verified.map((x) => <label key={x.id} className="check"><input type="checkbox" checked={deps.includes(x.id)}
                    onChange={(e) => setDeps(e.target.checked ? [...deps, x.id] : deps.filter((i) => i !== x.id))} /> {x.full_name} ({x.relation})</label>)}
                {plan.employee_share > 0 && <p className="muted">About {money(plan.employee_share * (1 + deps.length))} BDT a month from your salary.</p>}
              </fieldset>
            )}
            {plan?.kind === "life" && (
              <fieldset className="wide"><legend>Nominees (shares add up to 100)</legend>
                {noms.map((n, i) => (
                  <div key={i} className="form">
                    <label>Name<input required minLength={2} maxLength={120} value={n.name} onChange={(e) => setNom(i, { name: e.target.value })} /></label>
                    <label>Relation<input required minLength={2} maxLength={30} value={n.relation} onChange={(e) => setNom(i, { relation: e.target.value })} /></label>
                    <label>Share (%)<input type="number" required min={1} max={100} step={1} value={n.share || ""} onChange={(e) => setNom(i, { share: Math.trunc(Number(e.target.value)) })} /></label>
                    {noms.length > 1 && <div className="buttons"><button type="button" onClick={() => setNoms(noms.filter((_, j) => j !== i))}>Remove</button></div>}
                  </div>))}
                {noms.length < 5 && <div className="buttons"><button type="button" onClick={() => setNoms([...noms, { name: "", relation: "", share: 0 }])}>Add nominee</button></div>}
              </fieldset>
            )}
            {!d.window && <label className="wide">Life event (needed to enrol, change or leave outside the window)<input maxLength={200} value={note}
              onChange={(e) => { go.reset(); leave.reset(); setNote(e.target.value); }} placeholder="e.g. Married on 2026-11-20" /></label>}
            {plan && waiting(plan.id) && <p className="muted wide">A change to this plan is waiting for approval: cancel it below to ask for another.</p>}
            <div className="buttons"><button className="primary" disabled={go.isPending || !plan || waiting(plan.id)}>{plan && current(plan.id) ? "Change cover" : "Enrol"}</button>
              {plan && current(plan.id) && <button type="button" disabled={leave.isPending || waiting(plan.id)}
                onClick={() => { go.reset(); leave.mutate(plan.id); }}>Leave plan</button>}</div>
            {err && <p className="error wide">{err instanceof api.ApiError ? errorText(err) : err.message}</p>}
            {sent && <p className="wide" role="status">{sent.approver ? `Sent to ${approverText(sent.approver)}.` : `Done: ${humanize(sent.status)}.`}</p>}
          </form>
          </Drawer>
        </>
      )}
      {cancel.isError && <p className="error">{errorText(cancel.error)}</p>}
      {d.enrolments.length > 0 && <EnrolmentTable rows={d.enrolments} onCancel={(id) => cancel.mutate(id)} busy={cancel.isPending} />}
    </section>
  );
}

/** Enrolments; `onCancel` adds a Cancel button to pending rows (own enrolments only), otherwise an Employee column. */
export function EnrolmentTable({ rows, onCancel, busy }: { rows: Enrolment[]; onCancel?: (id: number) => void; busy?: boolean }) {
  return (
    <div className="table-wrap"><table className="grid"><thead><tr>{!onCancel && <th>Employee</th>}<th>Plan</th><th>Kind</th><th>Dependants</th><th>Reason</th><th>Status</th><th>From</th><th>Until</th>
      <th>Monthly (BDT)</th>{onCancel && <th></th>}</tr></thead>
      <tbody>{rows.map((e) => (
        <tr key={e.id}>{!onCancel && <td>{e.employee_code} <span className="muted">{e.employee_name}</span></td>}
          <td>{e.plan}</td><td>{humanize(e.kind)}</td><td>{e.kind === "health" ? e.dependants : ""}</td><td>{humanize(e.reason)}</td><td>{e.action === "leave" ? `Leave (${humanize(e.status)})` : humanize(e.status)}</td>
          {e.action === "leave" ? <td colSpan={2}>{e.ends ? `Cover ends after ${e.ends}` : ""}</td>  // a leave row only marks where cover stops
            : e.starts && e.ends && e.ends < e.starts ? <td colSpan={2} className="muted">Never started</td> : <><td>{e.starts ?? ""}</td><td>{e.ends ?? ""}</td></>}
          <td>{e.action === "leave" ? "" : e.monthly_allowance ? `+${money(e.monthly_allowance)}` : e.monthly_deduction ? `−${money(e.monthly_deduction)}` : "0"}</td>
          {onCancel && <td>{e.status === "pending" && <button disabled={busy} onClick={() => onCancel(e.id)}>Cancel</button>}</td>}</tr>))}</tbody></table></div>
  );
}

const blank = { kind: "expense" as "expense" | "medical", category: "", spent_on: "", amount: 0, description: "", dependant: "" };

function Claims({ d }: { d: MyBenefits }) {
  const qc = useQueryClient();
  const refresh = () => qc.invalidateQueries({ queryKey: ["benefits"] });
  const [f, setF] = useState(blank);
  const [file, setFile] = useState<File | null>(null);
  const [inputKey, setInputKey] = useState(0);
  const [open, setOpen] = useState(false);
  const cats = d.categories[f.kind] ?? [];
  const verified = d.dependants.filter((x) => x.status === "verified");
  const go = useMutation({
    mutationFn: () => {
      if (!file) throw new Error("Choose the receipt.");
      const bad = receiptProblem(file);
      if (bad) throw new Error(bad);
      return api.submitClaim({ kind: f.kind, category: f.category || cats[0], spent_on: f.spent_on, amount: f.amount, description: f.description.trim(),
        dependant_id: f.kind === "medical" && f.dependant ? Number(f.dependant) : null }, file);
    },
    onSuccess: () => { setF(blank); setFile(null); setInputKey((k) => k + 1); setOpen(false); refresh(); },
  });
  const cancel = useMutation({ mutationFn: api.cancelClaim, onSuccess: refresh });
  return (
    <section>
      <Head title="Expense and medical claims" action={d.offered && <button className="primary" onClick={() => { go.reset(); setOpen(true); }}>Make a claim</button>} />
      {go.isSuccess && <p className="ui-callout info" role="status">Claim sent to {approverText(go.data.approver)}.</p>}
      {d.offered ? (
        <>
          <p className="muted">Claim within {d.claim_within_days} days of spending, with the receipt. An expense claim is at most {money(d.expense_max_per_claim)} BDT.
            Medical: {money(d.medical_used_this_year)} of {money(d.medical_yearly_cap)} BDT used this year (shared with your dependants). Approved claims are paid with your salary.</p>
          <Drawer open={open} title="Make a claim" onClose={() => setOpen(false)}>
          <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
            <label>Kind<select value={f.kind} onChange={(e) => { go.reset(); setF({ ...f, kind: e.target.value as "expense" | "medical", category: "", dependant: "" }); }}>
              <option value="expense">Expense</option><option value="medical">Medical</option></select></label>
            <label>Category<select value={f.category || cats[0] || ""} onChange={(e) => setF({ ...f, category: e.target.value })}>
              {cats.map((c) => <option key={c} value={c}>{humanize(c)}</option>)}</select></label>
            <label>Spent on<input type="date" required max={isoDay(new Date())} value={f.spent_on} onChange={(e) => setF({ ...f, spent_on: e.target.value })} /></label>
            <label>Amount (BDT)<input type="number" required min={1} step={1} value={f.amount || ""} onChange={(e) => setF({ ...f, amount: Math.trunc(Number(e.target.value)) })} /></label>
            {f.kind === "medical" && <label>For<select value={f.dependant} onChange={(e) => setF({ ...f, dependant: e.target.value })}>
              <option value="">Myself</option>{verified.map((x) => <option key={x.id} value={x.id}>{x.full_name} ({x.relation})</option>)}</select></label>}
            <label className="wide">Description<input required minLength={3} maxLength={200} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></label>
            <label>Receipt (PDF, PNG or JPEG, up to 5 MB)<input key={inputKey} required type="file" accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)} /></label>
            <div className="buttons"><button className="primary" disabled={go.isPending}>Send claim</button></div>
            {go.isError && <p className="error wide">{go.error instanceof api.ApiError ? errorText(go.error) : go.error.message}</p>}
          </form>
          </Drawer>
        </>
      ) : <EmptyState title="The company does not offer expense or medical claims" />}
      {cancel.isError && <p className="error">{errorText(cancel.error)}</p>}
      {d.claims.length > 0 ? <ClaimTable rows={d.claims} onCancel={(id) => cancel.mutate(id)} busy={cancel.isPending} />
        : d.offered && <EmptyState title="No claims yet" />}
    </section>
  );
}

/** Claims with a receipt download; `onCancel` adds a Cancel button to pending rows (own claims only). */
export function ClaimTable({ rows, onCancel, busy }: { rows: Claim[]; onCancel?: (id: number) => void; busy?: boolean }) {
  const receipt = useMutation({ mutationFn: (id: number) => api.downloadProtected(api.receiptPath(id), `receipt-${id}`) });
  return (
    <>
      {receipt.isError && <p className="error">{errorText(receipt.error)}</p>}
      <div className="table-wrap"><table className="grid"><thead><tr>{!onCancel && <th>Employee</th>}<th>Spent on</th><th>Kind</th><th>For</th><th className="num">Amount (BDT)</th><th>Description</th><th>Status</th><th></th></tr></thead>
        <tbody>{rows.map((c) => (
          <tr key={c.id}>
            {!onCancel && <td>{c.employee_code} <span className="muted">{c.employee_name}</span></td>}
            <td>{c.spent_on}</td><td>{humanize(c.kind)}: {humanize(c.category)}</td><td>{c.for_whom}</td><td className="num">{money(c.amount)}</td><td>{c.description}</td>
            <td><Status value={c.status} />{c.waiting_for && <span className="muted"> · with the {c.waiting_for}</span>}
              {c.status === "approved" && c.paid_with && <span className="muted"> · Paid with the {c.paid_with} salary</span>}</td>
            <td><button className="link" disabled={receipt.isPending} onClick={() => receipt.mutate(c.id)}>Receipt</button>
              {onCancel && c.status === "pending" && <button disabled={busy} onClick={() => onCancel(c.id)}>Cancel</button>}</td>
          </tr>))}</tbody></table></div>
    </>
  );
}

function Loans() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["loans", "me"], queryFn: api.myLoans });
  const refresh = () => qc.invalidateQueries({ queryKey: ["loans"] });
  const [f, setF] = useState({ amount: 0, months: 1, reason: "" });
  const [open, setOpen] = useState(false);
  const go = useMutation({
    mutationFn: () => api.askLoan({ ...f, reason: f.reason.trim() }),
    onSuccess: () => { setF({ amount: 0, months: 1, reason: "" }); setOpen(false); refresh(); },
  });
  const cancel = useMutation({ mutationFn: api.cancelLoan, onSuccess: refresh });
  if (q.isPending) return <Loading />;
  if (q.isError) return <p className="error" role="alert">{errorText(q.error)}</p>;
  const d = q.data;
  return (
    <section>
      <Head title="Salary loans" action={d.offered && <button className="primary" onClick={() => { go.reset(); setOpen(true); }}>Ask for a loan</button>} />
      {go.isSuccess && <p className="ui-callout info" role="status">Sent to {approverText(go.data.approver)}: {money(go.data.instalment)} BDT a month if approved.</p>}
      {d.offered ? (
        <>
          <p className="muted">Interest-free, repaid in equal monthly deductions from your salary. The HR manager approves. Any balance left when you leave is
            deducted from your final settlement. You can ask for up to {money(d.max_amount)} BDT over at most {d.max_months} months, with an instalment of at most {money(d.max_instalment)} BDT.</p>
          <Drawer open={open} title="Ask for a salary loan" onClose={() => setOpen(false)}>
          <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
            <label>Amount (BDT)<input type="number" required min={1} max={d.max_amount || undefined} step={1} value={f.amount || ""}
              onChange={(e) => { go.reset(); setF({ ...f, amount: Math.trunc(Number(e.target.value)) }); }} /></label>
            <label>Months<input type="number" required min={1} max={d.max_months || 36} value={f.months} onChange={(e) => setF({ ...f, months: Number(e.target.value) })} /></label>
            <label className="wide">Reason<input required minLength={3} maxLength={200} value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} /></label>
            {f.amount > 0 && f.months > 0 && <p className="wide muted">About {money(Math.ceil(f.amount / f.months))} BDT a month.</p>}
            <div className="buttons"><button className="primary" disabled={go.isPending}>Ask for a loan</button></div>
            {go.isError && <p className="error wide">{errorText(go.error)}</p>}
          </form>
          </Drawer>
        </>
      ) : <EmptyState title="The company does not offer salary loans" />}
      {cancel.isError && <p className="error">{errorText(cancel.error)}</p>}
      {d.loans.length === 0 ? d.offered && <EmptyState title="No loans" /> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Asked</th><th className="num">Amount (BDT)</th><th className="num">Months</th><th className="num">Instalment</th><th>Reason</th><th>Status</th><th className="num">Repaid</th><th className="num">Left</th><th><span className="sr-only">Actions</span></th></tr></thead>
          <tbody>{d.loans.map((l) => (
            <tr key={l.id}><td>{l.created_at.slice(0, 10)}</td><td className="num">{money(l.amount)}</td><td className="num">{l.months}</td><td className="num">{money(l.instalment)}</td><td>{l.reason}</td>
              <td><Status value={l.status} />{l.paid_with && <span className="muted"> paid with the {l.paid_with} salary</span>}</td><td className="num">{money(l.repaid)}</td><td className="num">{money(l.remaining)}</td>
              <td>{l.status === "pending" && <button disabled={cancel.isPending} onClick={() => cancel.mutate(l.id)}>Cancel</button>}</td></tr>))}</tbody></table></div>
      )}
    </section>
  );
}
