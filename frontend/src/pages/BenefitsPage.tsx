import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { approverText, errorText, humanize, isoDay, receiptProblem } from "../format";
import type { Claim, MyBenefits } from "../types";

export const money = (n: number) => n.toLocaleString("en-BD");

/** Own dependants, expense and medical claims, and salary loans. */
export default function BenefitsPage() {
  const q = useQuery({ queryKey: ["benefits", "me"], queryFn: api.myBenefits });
  return (
    <div className="page">
      <h2>Benefits</h2>
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : <>
        <Dependants d={q.data} />
        <Claims d={q.data} />
      </>}
      <Loans />
    </div>
  );
}

function Dependants({ d }: { d: MyBenefits }) {
  const qc = useQueryClient();
  const refresh = () => qc.invalidateQueries({ queryKey: ["benefits"] });
  const [f, setF] = useState({ full_name: "", relation: "spouse" as "spouse" | "child", birth_date: "" });
  const add = useMutation({
    mutationFn: () => api.addDependant({ ...f, full_name: f.full_name.trim() }),
    onSuccess: () => { setF({ full_name: "", relation: "spouse", birth_date: "" }); refresh(); },
  });
  const remove = useMutation({ mutationFn: api.removeDependant, onSuccess: refresh });
  return (
    <section>
      <h3>Dependants</h3>
      <p className="muted">Your spouse and children. HR checks the marriage or birth certificate before a dependant can be on a medical claim.</p>
      <form className="form" onSubmit={(e) => { e.preventDefault(); add.mutate(); }}>
        <label>Full name<input required minLength={2} maxLength={120} value={f.full_name} onChange={(e) => { add.reset(); setF({ ...f, full_name: e.target.value }); }} /></label>
        <label>Relation<select value={f.relation} onChange={(e) => setF({ ...f, relation: e.target.value as "spouse" | "child" })}>
          <option value="spouse">Spouse</option><option value="child">Child</option></select></label>
        <label>Date of birth<input type="date" required max={isoDay(new Date())} value={f.birth_date} onChange={(e) => setF({ ...f, birth_date: e.target.value })} /></label>
        <div className="buttons"><button className="primary" disabled={add.isPending}>Add dependant</button></div>
        {add.isError && <p className="error wide">{errorText(add.error)}</p>}
        {add.isSuccess && <p className="wide" role="status">Added. HR will verify it.</p>}
      </form>
      {remove.isError && <p className="error">{errorText(remove.error)}</p>}
      {d.dependants.length > 0 && (
        <table className="grid"><thead><tr><th>Name</th><th>Relation</th><th>Born</th><th>Status</th><th></th></tr></thead>
          <tbody>{d.dependants.map((x) => (
            <tr key={x.id}><td>{x.full_name}</td><td>{humanize(x.relation)}</td><td>{x.birth_date}</td><td>{humanize(x.status)}</td>
              <td><button disabled={remove.isPending} onClick={() => remove.mutate(x.id)}>Remove</button></td></tr>))}</tbody></table>
      )}
    </section>
  );
}

const blank = { kind: "expense" as "expense" | "medical", category: "", spent_on: "", amount: 0, description: "", dependant: "" };

function Claims({ d }: { d: MyBenefits }) {
  const qc = useQueryClient();
  const refresh = () => qc.invalidateQueries({ queryKey: ["benefits"] });
  const [f, setF] = useState(blank);
  const [file, setFile] = useState<File | null>(null);
  const [inputKey, setInputKey] = useState(0);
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
    onSuccess: () => { setF(blank); setFile(null); setInputKey((k) => k + 1); refresh(); },
  });
  const cancel = useMutation({ mutationFn: api.cancelClaim, onSuccess: refresh });
  return (
    <section>
      <h3>Expense and medical claims</h3>
      {d.offered ? (
        <>
          <p className="muted">Claim within {d.claim_within_days} days of spending, with the receipt. An expense claim is at most {money(d.expense_max_per_claim)} BDT.
            Medical: {money(d.medical_used_this_year)} of {money(d.medical_yearly_cap)} BDT used this year (shared with your dependants). Approved claims are paid with your salary.</p>
          <form className="form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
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
            {go.isSuccess && <p className="wide" role="status">Sent to {approverText(go.data.approver)}.</p>}
          </form>
        </>
      ) : <p className="muted">The company does not offer expense or medical claims.</p>}
      {cancel.isError && <p className="error">{errorText(cancel.error)}</p>}
      {d.claims.length > 0 && <ClaimTable rows={d.claims} onCancel={(id) => cancel.mutate(id)} busy={cancel.isPending} />}
    </section>
  );
}

/** Claims with a receipt download; `onCancel` adds a Cancel button to pending rows (own claims only). */
export function ClaimTable({ rows, onCancel, busy }: { rows: Claim[]; onCancel?: (id: number) => void; busy?: boolean }) {
  const receipt = useMutation({ mutationFn: (id: number) => api.downloadProtected(api.receiptPath(id), `receipt-${id}`) });
  return (
    <>
      {receipt.isError && <p className="error">{errorText(receipt.error)}</p>}
      <table className="grid"><thead><tr>{!onCancel && <th>Employee</th>}<th>Spent on</th><th>Kind</th><th>For</th><th>Amount (BDT)</th><th>Description</th><th>Status</th><th></th></tr></thead>
        <tbody>{rows.map((c) => (
          <tr key={c.id}>
            {!onCancel && <td>{c.employee_code} <span className="muted">{c.employee_name}</span></td>}
            <td>{c.spent_on}</td><td>{humanize(c.kind)}: {humanize(c.category)}</td><td>{c.for_whom}</td><td>{money(c.amount)}</td><td>{c.description}</td>
            <td>{humanize(c.status)}{c.waiting_for && <span className="muted"> · with the {c.waiting_for}</span>}
              {c.status === "approved" && c.paid_with && <span className="muted"> · Paid with the {c.paid_with} salary</span>}</td>
            <td><button className="link" disabled={receipt.isPending} onClick={() => receipt.mutate(c.id)}>Receipt</button>
              {onCancel && c.status === "pending" && <button disabled={busy} onClick={() => onCancel(c.id)}>Cancel</button>}</td>
          </tr>))}</tbody></table>
    </>
  );
}

function Loans() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["loans", "me"], queryFn: api.myLoans });
  const refresh = () => qc.invalidateQueries({ queryKey: ["loans"] });
  const [f, setF] = useState({ amount: 0, months: 1, reason: "" });
  const go = useMutation({
    mutationFn: () => api.askLoan({ ...f, reason: f.reason.trim() }),
    onSuccess: () => { setF({ amount: 0, months: 1, reason: "" }); refresh(); },
  });
  const cancel = useMutation({ mutationFn: api.cancelLoan, onSuccess: refresh });
  if (q.isPending) return null;
  if (q.isError) return <p className="error">{errorText(q.error)}</p>;
  const d = q.data;
  return (
    <section>
      <h3>Salary loans</h3>
      {d.offered ? (
        <>
          <p className="muted">Interest-free, repaid in equal monthly deductions from your salary. The HR manager approves. Any balance left when you leave is
            deducted from your final settlement. You can ask for up to {money(d.max_amount)} BDT over at most {d.max_months} months, with an instalment of at most {money(d.max_instalment)} BDT.</p>
          <form className="form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
            <label>Amount (BDT)<input type="number" required min={1} max={d.max_amount || undefined} step={1} value={f.amount || ""}
              onChange={(e) => { go.reset(); setF({ ...f, amount: Math.trunc(Number(e.target.value)) }); }} /></label>
            <label>Months<input type="number" required min={1} max={d.max_months || 36} value={f.months} onChange={(e) => setF({ ...f, months: Number(e.target.value) })} /></label>
            <label className="wide">Reason<input required minLength={3} maxLength={200} value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} /></label>
            {f.amount > 0 && f.months > 0 && <p className="wide muted">About {money(Math.ceil(f.amount / f.months))} BDT a month.</p>}
            <div className="buttons"><button className="primary" disabled={go.isPending}>Ask for a loan</button></div>
            {go.isError && <p className="error wide">{errorText(go.error)}</p>}
            {go.isSuccess && <p className="wide" role="status">Sent to {approverText(go.data.approver)}: {money(go.data.instalment)} BDT a month if approved.</p>}
          </form>
        </>
      ) : <p className="muted">The company does not offer salary loans.</p>}
      {cancel.isError && <p className="error">{errorText(cancel.error)}</p>}
      {d.loans.length > 0 && (
        <table className="grid"><thead><tr><th>Asked</th><th>Amount (BDT)</th><th>Months</th><th>Instalment</th><th>Reason</th><th>Status</th><th>Repaid</th><th>Left</th><th></th></tr></thead>
          <tbody>{d.loans.map((l) => (
            <tr key={l.id}><td>{l.created_at.slice(0, 10)}</td><td>{money(l.amount)}</td><td>{l.months}</td><td>{money(l.instalment)}</td><td>{l.reason}</td>
              <td>{humanize(l.status)}{l.paid_with && <span className="muted"> · paid with the {l.paid_with} salary</span>}</td><td>{money(l.repaid)}</td><td>{money(l.remaining)}</td>
              <td>{l.status === "pending" && <button disabled={cancel.isPending} onClick={() => cancel.mutate(l.id)}>Cancel</button>}</td></tr>))}</tbody></table>
      )}
    </section>
  );
}
