import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { LetterIn, LetterRow, Me, TemplateField, TemplateIn } from "../types";

/** Placeholders every template may use; a template adds up to 8 fields of its own. */
const BUILT_IN = ["employee_name", "employee_code", "designation", "department", "join_date", "manager_name", "company_name", "today"];
const MAX_FIELDS = 8;
const STATUSES = ["pending", "issued", "rejected", "cancelled", "expired"];

/** The values to send: one per template field (trimmed), nothing else. */
export const letterFields = (fields: TemplateField[], values: Record<string, string>): Record<string, string> =>
  Object.fromEntries(fields.map((f) => [f.name, (values[f.name] ?? "").trim()]));

/** What the signature column says about a letter. */
export const signatureText = (l: Pick<LetterRow, "requires_signature" | "signature_status" | "signed_at">) =>
  !l.requires_signature ? "Not needed" : l.signature_status === "signed" ? `Signed ${l.signed_at?.slice(0, 10) ?? ""}`.trim()
    : l.signature_status === "pending" ? "Waiting for signature" : "Asked for";

/** Employment-verification letters (plain text, HR prints and signs it); issued letters as PDFs; HR drafts letters from templates. */
export default function LettersPage({ user }: { user: Me }) {
  const hr = user.permissions.includes("letter.generate");
  const [code, setCode] = useState("");
  const make = useMutation({ mutationFn: () => api.verificationLetter(hr ? code.trim().toUpperCase() || undefined : undefined) });
  return (
    <div className="page">
      <h2>Letters</h2>
      <form className="inline-form" onSubmit={(e) => { e.preventDefault(); make.mutate(); }}>
        {hr && <label>Employee code (empty: yourself)<input pattern="EMP-[0-9]{1,6}" placeholder="EMP-012" value={code} onChange={(e) => setCode(e.target.value)} /></label>}
        <button className="primary" disabled={make.isPending}>Employment verification letter</button>
      </form>
      {make.isError && <p className="error">{errorText(make.error)}</p>}
      {make.data && (
        <section>
          <p className="muted">{make.data.status}. It never contains pay.</p>
          <pre className="letter">{make.data.letter}</pre>
          <div className="buttons"><button onClick={() => window.print()}>Print</button></div>
        </section>
      )}
      {user.permissions.includes("signature.self") && <MyLetters />}
      {hr && <DraftLetter />}
      {hr && <AllLetters />}
      {user.permissions.includes("letter.template") && <Templates />}
    </div>
  );
}

function MyLetters() {
  const q = useQuery({ queryKey: ["letters", "me"], queryFn: api.myLetters });
  return (
    <section>
      <h3>My letters</h3>
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <p className="muted">No letters yet.</p> : <LetterTable rows={q.data} />}
    </section>
  );
}

/** Letters as a table. `all`: HR's list, with the employee, the status and withdraw for pending ones (the server allows only the drafter). */
function LetterTable({ rows, all }: { rows: LetterRow[]; all?: boolean }) {
  const qc = useQueryClient();
  const download = useMutation({ mutationFn: (l: LetterRow) => api.downloadProtected(api.letterPath(l.id), `letter-${l.id}.pdf`) });
  const cancel = useMutation({ mutationFn: api.cancelLetter, onSuccess: () => ["letters", "approvals"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })) });
  const error = download.error ?? cancel.error;
  return (
    <>
      <table className="grid"><thead><tr>{all && <th>Employee</th>}<th>Letter</th>{all && <th>Status</th>}<th>Issued</th><th>Signature</th><th></th></tr></thead>
        <tbody>{rows.map((l) => (
          <tr key={l.id}>
            {all && <td>{l.employee_code} <span className="muted">{l.employee_name}</span></td>}
            <td>{l.template} <span className="muted">v{l.template_version}</span></td>
            {all && <td>{humanize(l.status)}</td>}
            <td>{l.issued_at?.slice(0, 10) ?? "—"}</td>
            <td>{signatureText(l)}</td>
            <td className="buttons">
              {l.status === "issued" && <button disabled={download.isPending} onClick={() => { cancel.reset(); download.mutate(l); }}>Download</button>}
              {!all && l.signature_status === "pending" && <Link to="/sign">Sign it</Link>}
              {all && l.status === "pending" && <button disabled={cancel.isPending} onClick={() => { download.reset(); if (window.confirm("Withdraw this letter? It leaves the approval queue.")) cancel.mutate(l.id); }}>Withdraw</button>}
            </td>
          </tr>
        ))}</tbody></table>
      {error && <p className="error">{errorText(error)}</p>}
    </>
  );
}

function AllLetters() {
  const [status, setStatus] = useState("pending");
  const q = useQuery({ queryKey: ["letters", "all", status], queryFn: () => api.letters(status || undefined) });
  return (
    <section>
      <h3>Letters</h3>
      <label className="inline">Show<select value={status} onChange={(e) => setStatus(e.target.value)}>
        <option value="">All</option>{STATUSES.map((s) => <option key={s} value={s}>{humanize(s)}</option>)}</select></label>
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <p className="muted">No letters.</p> : <LetterTable rows={q.data} all />}
    </section>
  );
}

/** HR drafts a letter from a template: preview it, then send it to the HR manager for approval. Any change needs a new preview. */
function DraftLetter() {
  const qc = useQueryClient();
  const t = useQuery({ queryKey: ["letters", "templates"], queryFn: api.letterTemplates });
  const [tid, setTid] = useState("");
  const [code, setCode] = useState("");
  const [values, setValues] = useState<Record<string, string>>({});
  const tpl = t.data?.find((x) => x.id === Number(tid));
  const body = (): LetterIn => ({ template_id: Number(tid), employee_code: code.trim().toUpperCase(), fields: letterFields(tpl?.fields ?? [], values) });
  const preview = useMutation({ mutationFn: () => api.previewLetter(body()) });
  const send = useMutation({
    mutationFn: () => api.draftLetter(body()),
    onSuccess: () => { preview.reset(); setValues({}); ["letters", "approvals"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); },
  });
  const edit = (go: () => void) => { preview.reset(); send.reset(); go(); };
  return (
    <details className="card">
      <summary>Draft a letter</summary>
      {t.isError && <p className="error">{errorText(t.error)}</p>}
      <form className="form" onSubmit={(e) => { e.preventDefault(); send.reset(); preview.mutate(); }}>
        <label>Template<select required value={tid} onChange={(e) => edit(() => { setTid(e.target.value); setValues({}); })}>
          <option value="">Choose…</option>{t.data?.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
        <label>Employee code<input required pattern="EMP-[0-9]{1,6}" placeholder="EMP-012" value={code} onChange={(e) => edit(() => setCode(e.target.value))} /></label>
        {tpl?.fields.map((f) => (
          <label key={f.name}>{f.label}<input required maxLength={300} value={values[f.name] ?? ""} onChange={(e) => edit(() => setValues({ ...values, [f.name]: e.target.value }))} /></label>
        ))}
        {tpl?.requires_signature && <p className="muted wide">The person must e-sign this letter after it is issued.</p>}
        <div className="buttons wide">
          <button disabled={preview.isPending}>Preview</button>
          {preview.isSuccess && <button type="button" className="primary" disabled={send.isPending} onClick={() => send.mutate()}>Send for approval</button>}
        </div>
        {(preview.error ?? send.error) && <p className="error wide">{errorText(preview.error ?? send.error)}</p>}
        {send.isSuccess && <p className="wide" role="status">Sent for approval (request #{send.data.approval_id}). The letter is issued once it is approved.</p>}
      </form>
      {preview.data && <pre className="letter">{preview.data.body}</pre>}
    </details>
  );
}

const blank: TemplateIn = { key: "", name: "", body: "", fields: [], requires_signature: false };

/** HR manager: the active templates. Saving a template under an existing key makes a new version; letters keep the version they used. */
function Templates() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["letters", "templates"], queryFn: api.letterTemplates });
  const [editing, setEditing] = useState<TemplateIn | null>(null);
  const refresh = () => qc.invalidateQueries({ queryKey: ["letters", "templates"] });
  const starters = useMutation({ mutationFn: api.loadStarterTemplates, onSuccess: refresh });
  const retire = useMutation({ mutationFn: api.retireTemplate, onSuccess: refresh });
  return (
    <section>
      <h3>Templates</h3>
      <div className="buttons">
        <button onClick={() => setEditing(blank)}>New template</button>
        <button disabled={starters.isPending} onClick={() => { retire.reset(); starters.mutate(); }}>Load starter templates</button>
      </div>
      {starters.data && <p role="status">{starters.data.added.length ? `Added: ${starters.data.added.join(", ")}.` : "All starter templates are already there."}</p>}
      {(starters.error ?? retire.error) && <p className="error">{errorText(starters.error ?? retire.error)}</p>}
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <p className="muted">No templates yet.</p> : (
        <table className="grid"><thead><tr><th>Name</th><th>Key</th><th>Version</th><th>Signature</th><th></th></tr></thead>
          <tbody>{q.data.map((x) => (
            <tr key={x.id}><td>{x.name}</td><td>{x.key}</td><td>{x.version}</td><td>{x.requires_signature ? "Asked for" : "Not needed"}</td>
              <td className="buttons">
                <button onClick={() => setEditing({ key: x.key, name: x.name, body: x.body, fields: x.fields, requires_signature: x.requires_signature })}>Edit</button>
                <button disabled={retire.isPending} onClick={() => { starters.reset(); if (window.confirm(`Retire "${x.name}"? HR can no longer draft letters from it.`)) retire.mutate(x.key); }}>Retire</button>
              </td></tr>
          ))}</tbody></table>
      )}
      {editing && <TemplateForm key={editing.key || "new"} start={editing} onDone={() => setEditing(null)} />}
    </section>
  );
}

function TemplateForm({ start, onDone }: { start: TemplateIn; onDone: () => void }) {
  const qc = useQueryClient();
  const [f, setF] = useState(start);
  const save = useMutation({
    mutationFn: () => api.saveTemplate({ ...f, key: f.key.trim(), name: f.name.trim(), fields: f.fields.map((x) => ({ name: x.name.trim(), label: x.label.trim() })) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["letters", "templates"] }); onDone(); },
  });
  const setField = (i: number, patch: Partial<TemplateField>) => setF({ ...f, fields: f.fields.map((x, j) => (j === i ? { ...x, ...patch } : x)) });
  return (
    <form className="form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
      <label>Key<input required pattern="[a-z][a-z_]{1,29}" title="Lower-case letters and _" readOnly={!!start.key} value={f.key} onChange={(e) => setF({ ...f, key: e.target.value })} /></label>
      <label className="wide">Name<input required minLength={3} maxLength={80} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
      <label className="wide">Text<textarea required rows={14} minLength={20} maxLength={8000} value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} /></label>
      <p className="muted wide">Write {"{{ placeholder }}"} where a value goes. Built in: {BUILT_IN.join(", ")}. You can also use the names of your own fields below.</p>
      <fieldset className="wide"><legend>Your own fields (up to {MAX_FIELDS})</legend>
        {f.fields.map((x, i) => (
          <div key={i} className="inline-form">
            <label>Name<input required pattern="[a-z][a-z_]{1,29}" title="Lower-case letters and _" value={x.name} onChange={(e) => setField(i, { name: e.target.value })} /></label>
            <label>Label<input required minLength={2} maxLength={60} value={x.label} onChange={(e) => setField(i, { label: e.target.value })} /></label>
            <button type="button" onClick={() => setF({ ...f, fields: f.fields.filter((_, j) => j !== i) })}>Remove</button>
          </div>
        ))}
        <button type="button" disabled={f.fields.length >= MAX_FIELDS} onClick={() => setF({ ...f, fields: [...f.fields, { name: "", label: "" }] })}>Add a field</button>
      </fieldset>
      <label className="check wide"><input type="checkbox" checked={f.requires_signature} onChange={(e) => setF({ ...f, requires_signature: e.target.checked })} /> The person must e-sign the letter</label>
      <div className="buttons wide">
        <button className="primary" disabled={save.isPending}>{start.key ? "Save as a new version" : "Save"}</button>
        <button type="button" onClick={onDone}>Cancel</button>
      </div>
      {save.isError && <p className="error wide">{errorText(save.error)}</p>}
    </form>
  );
}
