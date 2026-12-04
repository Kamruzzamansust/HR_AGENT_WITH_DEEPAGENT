import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, saveCsv } from "../format";

const BLANK = { action: "", actor_code: "", target: "", since: "", until: "", status: "" };

/** Who did what to which record, and when. Never the content. Opening this page is itself recorded. */
export default function AuditPage() {
  const [draft, setDraft] = useState(BLANK);
  const [filters, setFilters] = useState(BLANK);
  const [page, setPage] = useState(1);
  const q = useQuery({ queryKey: ["audit", filters, page], queryFn: () => api.auditLog({ ...filters, actor_code: filters.actor_code.toUpperCase(), page }) });
  const pages = q.data ? Math.max(1, Math.ceil(q.data.total / q.data.page_size)) : 1;
  const [exporting, setExporting] = useState(false);
  const exportAll = async () => { // every page of the current search, up to 5,000 events (each page read is itself logged)
    setExporting(true);
    try {
      const rows: unknown[][] = [["when", "who", "code", "role", "action", "record", "result", "details"]];
      for (let p = 1; p <= Math.min(pages, 100); p++) {
        const part = await api.auditLog({ ...filters, actor_code: filters.actor_code.toUpperCase(), page: p });
        part.items.forEach((r) => rows.push([r.ts, r.actor_name ?? "system", r.actor_code ?? "", r.role ?? "", r.action, r.target ?? "", r.status, r.meta == null ? "" : JSON.stringify(r.meta)]));
      }
      saveCsv("audit-log.csv", rows);
    } finally { setExporting(false); }
  };
  const field = (k: keyof typeof BLANK, label: string, type = "text", placeholder = "") => (
    <label>{label}<input type={type} placeholder={placeholder} value={draft[k]} onChange={(e) => setDraft({ ...draft, [k]: e.target.value })} /></label>
  );
  return (
    <div className="page">
      <h2>Audit log</h2>
      <Retention />
      <form className="inline-form" onSubmit={(e) => { e.preventDefault(); setPage(1); setFilters(draft); }}>
        {field("action", "Action starts with", "text", "grievance.")}{field("actor_code", "Done by (code)", "text", "EMP-012")}{field("target", "Record contains", "text", "employee:42")}
        {field("since", "From", "date")}{field("until", "To", "date")}
        <label>Result<select value={draft.status} onChange={(e) => setDraft({ ...draft, status: e.target.value })}>
          <option value="">Any</option><option value="ok">ok</option><option value="denied">denied</option><option value="blocked">blocked</option></select></label>
        <button className="primary">Search</button>
        <button type="button" onClick={() => { setDraft(BLANK); setFilters(BLANK); setPage(1); }}>Clear</button>
        <button type="button" disabled={exporting || !q.data?.total} onClick={exportAll}>Export CSV</button>
      </form>
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : (
        <>
          <p className="muted">{q.data.total} event(s).</p>
          <div className="scroll"><table className="grid">
            <thead><tr><th>When</th><th>Who</th><th>Role</th><th>Action</th><th>Record</th><th>Result</th><th>Details</th></tr></thead>
            <tbody>{q.data.items.map((r) => (
              <tr key={r.id}>
                <td>{r.ts.replace("T", " ").slice(0, 19)}</td><td>{r.actor_name ?? "system"} <span className="muted">{r.actor_code ?? ""}</span></td><td>{r.role ?? ""}</td>
                <td><code>{r.action}</code></td><td>{r.target ?? ""}</td><td className={r.status === "ok" ? "" : "error"}>{r.status}</td>
                <td className="muted">{r.meta == null ? "" : JSON.stringify(r.meta)}</td>
              </tr>
            ))}</tbody>
          </table></div>
          <div className="buttons">
            <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Newer</button>
            <span className="muted">Page {page} of {pages}</span>
            <button disabled={page >= pages} onClick={() => setPage((p) => p + 1)}>Older</button>
          </div>
        </>
      )}
    </div>
  );
}

/** How long records are kept. The periods are placeholders until legal sets them; removal runs monthly and only when switched on. */
function Retention() {
  const q = useQuery({ queryKey: ["retention"], queryFn: api.retention });
  if (!q.data) return q.isError ? <p className="error">{errorText(q.error)}</p> : null;
  return (
    <details className="card">
      <summary>Retention: {q.data.enabled ? "removal is on" : "removal is off (counts only)"}</summary>
      <table className="grid"><thead><tr><th>Records</th><th>Kept for</th><th>Past that now</th></tr></thead>
        <tbody>{q.data.rules.map((r) => <tr key={r.rule}><td>{r.label}</td><td>{r.months} months</td><td>{r.due}</td></tr>)}</tbody></table>
      <p className="muted">The periods are placeholders until HR and legal confirm them. Employee records, pay history, appraisals, approvals and this log are not removed.</p>
    </details>
  );
}
