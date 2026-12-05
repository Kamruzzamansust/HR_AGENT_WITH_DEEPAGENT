import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize, kindLabel, when } from "../format";

/** The check's verdict: does the stored file still hash to what was signed? */
export const evidenceResult = (fileIntact: boolean) =>
  fileIntact ? { ok: true, text: "File unchanged since signing" } : { ok: false, text: "File differs from what was signed" };

// listing and checking are audited by the server, so neither refetches on its own
const QUIET = { refetchOnWindowFocus: false, staleTime: Infinity } as const;
type Filters = { status: string; kind: string; employee_code: string };

/** HR: who signed what, and a check that the signed file is unchanged. */
export default function SignatureRecordsPage() {
  const [form, setForm] = useState<Filters>({ status: "", kind: "", employee_code: "" });
  const [filters, setFilters] = useState<Filters>(form); // applied on Show, so typing a code does not call the API
  const [checked, setChecked] = useState<number | null>(null);
  const q = useQuery({ queryKey: ["signatures", "records", filters], queryFn: () => api.signatureRecords(filters), ...QUIET });
  return (
    <div className="page">
      <h2>Signature records</h2>
      <p className="muted">This is a record of acceptance, not a certified digital signature under the ICT Act 2006.</p>
      <form className="inline-form" onSubmit={(e) => { e.preventDefault(); setChecked(null); setFilters({ ...form, employee_code: form.employee_code.trim().toUpperCase() }); }}>
        <label>Status<select value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
          <option value="">All</option>{["pending", "signed", "cancelled"].map((s) => <option key={s} value={s}>{humanize(s)}</option>)}</select></label>
        <label>Kind<select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}>
          <option value="">All</option>{["letter", "policy", "charge"].map((k) => <option key={k} value={k}>{kindLabel(k)}</option>)}</select></label>
        <label>Employee code<input pattern="EMP-[0-9]{1,6}" placeholder="EMP-012" value={form.employee_code} onChange={(e) => setForm({ ...form, employee_code: e.target.value })} /></label>
        <button className="primary">Show</button>
      </form>
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <p className="muted">No records.</p> : (
        <table className="grid"><thead><tr><th>Employee</th><th>Kind</th><th>Document</th><th>Status</th><th>Signed</th><th></th></tr></thead>
          <tbody>{q.data.map((r) => (
            <tr key={r.id}>
              <td>{r.employee_code} <span className="muted">{r.employee_name}</span></td>
              <td>{kindLabel(r.kind)}</td><td>{r.title}</td><td>{humanize(r.status)}</td>
              <td>{r.signed_at ? <>{r.signed_name} <span className="muted">{when(r.signed_at)}</span></> : "—"}</td>
              <td><button onClick={() => setChecked(checked === r.id ? null : r.id)}>{checked === r.id ? "Hide" : "Check"}</button></td>
            </tr>
          ))}</tbody></table>
      )}
      {checked !== null && <Evidence id={checked} />}
    </div>
  );
}

function Evidence({ id }: { id: number }) {
  const q = useQuery({ queryKey: ["signatures", "evidence", id], queryFn: () => api.signatureEvidence(id), ...QUIET });
  if (q.isPending) return <p className="muted">Checking…</p>;
  if (q.isError) return <p className="error">{errorText(q.error)}</p>;
  const e = q.data;
  const result = evidenceResult(e.file_intact);
  return (
    <section className="card">
      <h3>{e.title} <span className="muted">{e.employee_code}</span></h3>
      <p role="status" className={result.ok ? "" : "error"}><strong>{result.text}</strong></p>
      <dl className="facts">
        <div><dt>Status</dt><dd>{humanize(e.status)}</dd></div>
        {e.signed_name && <div><dt>Signed name</dt><dd>{e.signed_name}</dd></div>}
        {e.signed_at && <div><dt>Signed at</dt><dd>{when(e.signed_at)}</dd></div>}
        {e.signed_from && <div><dt>From address</dt><dd>{e.signed_from}</dd></div>}
        <div className="wide"><dt>Fingerprint (SHA-256)</dt><dd><code>{e.document_sha256}</code></dd></div>
      </dl>
    </section>
  );
}
