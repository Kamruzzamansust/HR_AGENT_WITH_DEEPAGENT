import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";
import { ClaimTable, money } from "./BenefitsPage";

/** HR: verify dependants, and see everyone's claims and loans. Claims and loans are approved on the Approvals page. */
export default function BenefitsAdminPage() {
  return (
    <div className="page">
      <h2>Claims and loans</h2>
      <p className="muted">Claims and loans are approved or rejected on the Approvals page; this page lists them.</p>
      <DependantsWaiting />
      <AllClaims />
      <AllLoans />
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
      <h3>Dependants waiting</h3>
      <p className="muted">Check the marriage or birth certificate outside the system, then verify. Only verified dependants can be on a medical claim.</p>
      {verify.isError && <p className="error">{errorText(verify.error)}</p>}
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <p className="muted">None waiting.</p> : (
        <table className="grid"><thead><tr><th>Employee</th><th>Name</th><th>Relation</th><th>Born</th><th></th></tr></thead>
          <tbody>{q.data.map((x) => (
            <tr key={x.id}><td>{x.employee_code} <span className="muted">{x.employee_name}</span></td><td>{x.full_name}</td><td>{humanize(x.relation)}</td><td>{x.birth_date}</td>
              <td><button disabled={verify.isPending} onClick={() => verify.mutate({ id: x.id, ok: true })}>Verify</button>
                <button disabled={verify.isPending} onClick={() => verify.mutate({ id: x.id, ok: false })}>Reject</button></td></tr>))}</tbody></table>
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
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <p className="muted">No claims.</p> : <ClaimTable rows={q.data} />}
    </section>
  );
}

function AllLoans() {
  const q = useQuery({ queryKey: ["loans", "all"], queryFn: api.loans });
  return (
    <section>
      <h3>Loans</h3>
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <p className="muted">No loans.</p> : (
        <table className="grid"><thead><tr><th>Employee</th><th>Amount (BDT)</th><th>Months</th><th>Instalment</th><th>Reason</th><th>Status</th><th>Repaid</th><th>Left</th></tr></thead>
          <tbody>{q.data.map((l) => (
            <tr key={l.id}><td>{l.employee_code} <span className="muted">{l.employee_name}</span></td><td>{money(l.amount)}</td><td>{l.months}</td><td>{money(l.instalment)}</td>
              <td>{l.reason}</td><td>{humanize(l.status)}</td><td>{money(l.repaid)}</td><td>{money(l.remaining)}</td></tr>))}</tbody></table>
      )}
    </section>
  );
}
