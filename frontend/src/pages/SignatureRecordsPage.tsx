import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize, kindLabel, when } from "../format";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";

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
  const [checked, setChecked] = useState<{ id: number; title: string } | null>(null);
  const q = useQuery({ queryKey: ["signatures", "records", filters], queryFn: () => api.signatureRecords(filters), ...QUIET });
  return (
    <div className="page">
      <PageHeader title="Signature records" description={<>This is a record of acceptance, not a certified digital signature under the ICT Act 2006.</>} />
      <form className="ui-toolbar" aria-label="Filter records" onSubmit={(e) => { e.preventDefault(); setChecked(null); setFilters({ ...form, employee_code: form.employee_code.trim().toUpperCase() }); }}>
        <label>Status<select value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
          <option value="">All</option>{["pending", "signed", "cancelled"].map((s) => <option key={s} value={s}>{humanize(s)}</option>)}</select></label>
        <label>Kind<select value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}>
          <option value="">All</option>{["letter", "policy", "charge"].map((k) => <option key={k} value={k}>{kindLabel(k)}</option>)}</select></label>
        <label>Employee code<input pattern="EMP-[0-9]{1,6}" placeholder="EMP-012" value={form.employee_code} onChange={(e) => setForm({ ...form, employee_code: e.target.value })} /></label>
        <button className="primary">Show records</button>
      </form>
      {q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p> : q.data.length === 0 ? <EmptyState title="No records">No signature requests match these filters.</EmptyState> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Employee</th><th>Kind</th><th>Document</th><th>Status</th><th>Signed</th><th><span className="sr-only">Actions</span></th></tr></thead>
          <tbody>{q.data.map((r) => (
            <tr key={r.id}>
              <td><span className="ui-num">{r.employee_code}</span> <span className="muted">{r.employee_name}</span></td>
              <td>{kindLabel(r.kind)}</td><td>{r.title}</td><td><Status value={r.status} /></td>
              <td>{r.signed_at ? <>{r.signed_name} <span className="muted ui-num">{when(r.signed_at)}</span></> : <span className="muted">Not signed</span>}</td>
              <td className="actions"><button onClick={() => setChecked({ id: r.id, title: r.title })} aria-label={`Check the signed file of ${r.title} for ${r.employee_code}`}>Check</button></td>
            </tr>
          ))}</tbody></table></div>
      )}
      <Drawer open={checked !== null} title={checked ? `Check ${checked.title}` : ""} onClose={() => setChecked(null)}>
        {checked && <Evidence id={checked.id} />}
      </Drawer>
    </div>
  );
}

function Evidence({ id }: { id: number }) {
  const q = useQuery({ queryKey: ["signatures", "evidence", id], queryFn: () => api.signatureEvidence(id), ...QUIET });
  if (q.isPending) return <Loading />;
  if (q.isError) return <p className="error" role="alert">{errorText(q.error)}</p>;
  const e = q.data;
  const result = evidenceResult(e.file_intact);
  return (
    <section>
      <div className="title-row"><h3>{e.title}</h3><span className="muted ui-num">{e.employee_code}</span></div>
      <p role="status"><StatusBadge tone={result.ok ? "good" : "bad"}>{result.text}</StatusBadge></p>
      <dl className="facts">
        <div><dt>Status</dt><dd><Status value={e.status} /></dd></div>
        {e.signed_name && <div><dt>Signed name</dt><dd>{e.signed_name}</dd></div>}
        {e.signed_at && <div><dt>Signed at</dt><dd className="ui-num">{when(e.signed_at)}</dd></div>}
        {e.signed_from && <div><dt>From address</dt><dd className="ui-num">{e.signed_from}</dd></div>}
        <div className="wide"><dt>Fingerprint (SHA-256)</dt><dd><code>{e.document_sha256}</code></dd></div>
      </dl>
    </section>
  );
}
