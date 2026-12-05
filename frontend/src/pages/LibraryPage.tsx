import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize, isoDay } from "../format";
import type { Me, PolicyDoc, PolicyUploadIn } from "../types";

const ROLES = ["employee", "manager", "hr_executive", "hr_manager", "payroll_officer"];

/** Policies and documents the person may read. The HR manager also uploads new ones and new versions; the assistant cites them once indexed. */
export default function LibraryPage({ user }: { user: Me }) {
  const manage = user.permissions.includes("knowledge.manage");
  const q = useQuery({
    queryKey: ["library"], queryFn: api.policies,
    refetchInterval: (query) => (query.state.data?.some((d) => ["queued", "indexing"].includes(d.index_status)) ? 4000 : false), // an upload is being indexed
  });
  const download = useMutation({ mutationFn: (d: PolicyDoc) => api.downloadProtected(api.policyPath(d.id), `${d.title}.${d.file_type}`) });
  const qc = useQueryClient();
  const act = useMutation({ mutationFn: async ({ id, what }: { id: number; what: "retire" | "reindex" }): Promise<unknown> => (what === "retire" ? api.retirePolicy(id) : api.reindexPolicy(id)),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["library"] }) });
  const ack = useMutation({ mutationFn: api.acknowledgePolicy, onSuccess: () => ["library", "dashboard"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })) });
  const navigate = useNavigate();
  const signIt = useMutation({ mutationFn: api.signPolicy, onSuccess: () => navigate("/sign") }); // the signing itself happens on the Sign page
  const run = (go: () => void) => { [download, act, ack, signIt].forEach((m) => m.reset()); go(); }; // one action's error at a time
  const [shown, setShown] = useState<number | null>(null);
  const [asking, setAsking] = useState<number | null>(null);
  const docs = q.data ?? [];
  const categories = [...new Set(docs.map((d) => d.category))];

  return (
    <div className="page">
      <h2>Policy library</h2>
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : categories.map((c) => (
        <section key={c}>
          <h3>{humanize(c)}</h3>
          <table className="grid"><thead><tr><th>Title</th><th>Version</th><th>Effective</th><th>Access</th><th>Read and confirmed</th>{manage && <th>State</th>}<th></th></tr></thead>
            <tbody>{docs.filter((d) => d.category === c).map((d) => (
              <tr key={d.id} className={d.is_active ? "" : "muted"}>
                <td>{d.title}</td><td>{d.version}</td><td>{d.effective_date}</td><td>{humanize(d.classification)}</td>
                <td>{!d.requires_ack ? <span className="muted">not asked</span> : d.acknowledged ? "Confirmed" : !d.is_active ? "—" : d.ack_signature
                  ? <button disabled={signIt.isPending} onClick={() => run(() => signIt.mutate(d.id))}>Sign</button>
                  : <button disabled={ack.isPending} onClick={() => window.confirm(`Confirm that you have read "${d.title}" version ${d.version}?`) && run(() => ack.mutate(d.id))}>I have read it</button>}
                  {d.requires_ack && d.ack_due_on && <div className="muted">Confirm by {d.ack_due_on}</div>}</td>
                {manage && <td>{d.index_status !== "indexed" ? humanize(d.index_status) : d.is_active ? "Active" : "Retired"}</td>}
                <td className="buttons">
                  <button disabled={download.isPending} onClick={() => run(() => download.mutate(d))}>Download</button>
                  {manage && d.is_active && <button disabled={act.isPending} onClick={() => window.confirm(`Retire "${d.title}"? The assistant stops citing it at once.`) && run(() => act.mutate({ id: d.id, what: "retire" }))}>Retire</button>}
                  {manage && d.is_active && <button onClick={() => setAsking(asking === d.id ? null : d.id)}>{d.requires_ack ? "Confirm settings" : "Ask readers to confirm"}</button>}
                  {manage && d.requires_ack && <button onClick={() => setShown(shown === d.id ? null : d.id)}>{shown === d.id ? "Hide" : "Who confirmed"}</button>}
                  {manage && d.index_status === "failed" && <button disabled={act.isPending} onClick={() => run(() => act.mutate({ id: d.id, what: "reindex" }))}>Index again</button>}
                </td>
              </tr>
            ))}</tbody></table>
        </section>
      ))}
      {(download.error ?? act.error ?? ack.error ?? signIt.error) && <p className="error">{errorText(download.error ?? act.error ?? ack.error ?? signIt.error)}</p>}
      {manage && docs.filter((d) => d.id === asking && d.is_active).map((d) => <AskConfirm key={d.id} doc={d} onDone={() => setAsking(null)} />)}
      {manage && shown !== null && <Acks id={shown} />}
      {manage && <Upload active={docs.filter((d) => d.is_active)} />}
    </div>
  );
}

function Upload({ active }: { active: PolicyDoc[] }) {
  const qc = useQueryClient();
  const blank: PolicyUploadIn = { title: "", category: "", version: "1.0", effective_date: isoDay(new Date()), classification: "internal", allowed_roles: ROLES, supersedes_id: null, requires_ack: false };
  const [f, setF] = useState<PolicyUploadIn>(blank);
  const [file, setFile] = useState<File | null>(null);
  const [inputKey, setInputKey] = useState(0);
  const send = useMutation({
    mutationFn: () => api.uploadPolicy({ ...f, title: f.title.trim(), category: f.category.trim() }, file as File),
    onSuccess: () => { setF(blank); setFile(null); setInputKey((k) => k + 1); qc.invalidateQueries({ queryKey: ["library"] }); },
  });
  const replace = (id: string) => {
    const old = active.find((d) => d.id === Number(id));
    setF(old ? { ...f, supersedes_id: old.id, title: old.title, category: old.category, classification: old.classification, allowed_roles: old.allowed_roles, requires_ack: old.requires_ack } : { ...f, supersedes_id: null });
  };
  const toggle = (r: string) => setF({ ...f, allowed_roles: f.allowed_roles.includes(r) ? f.allowed_roles.filter((x) => x !== r) : [...f.allowed_roles, r] });
  return (
    <details className="card">
      <summary>Upload a policy or a new version</summary>
      <form className="form" onSubmit={(e) => { e.preventDefault(); if (file) send.mutate(); }}>
        <label className="wide">New version of<select value={f.supersedes_id ?? ""} onChange={(e) => replace(e.target.value)}>
          <option value="">Nothing: a new document</option>{active.map((d) => <option key={d.id} value={d.id}>{d.title} (v{d.version})</option>)}</select></label>
        <label className="wide">Title<input required minLength={3} maxLength={200} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></label>
        <label>Category<input required minLength={2} maxLength={40} value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })} /></label>
        <label>Version<input required maxLength={20} value={f.version} onChange={(e) => setF({ ...f, version: e.target.value })} /></label>
        <label>Effective from<input required type="date" value={f.effective_date} onChange={(e) => setF({ ...f, effective_date: e.target.value })} /></label>
        <label>Classification<select value={f.classification} onChange={(e) => setF({ ...f, classification: e.target.value })}>
          {["internal", "confidential", "restricted"].map((c) => <option key={c} value={c}>{humanize(c)}</option>)}</select></label>
        <fieldset className="wide"><legend>Who may read it (and the assistant may cite it to)</legend>
          {ROLES.map((r) => <label key={r} className="check"><input type="checkbox" checked={f.allowed_roles.includes(r)} onChange={() => toggle(r)} /> {humanize(r)}</label>)}</fieldset>
        <label className="check wide"><input type="checkbox" checked={f.requires_ack} onChange={(e) => setF({ ...f, requires_ack: e.target.checked })} /> Readers must confirm they have read it (they are notified when it becomes active)</label>
        <label className="wide">File (PDF or Word, up to 5 MB)<input key={inputKey} required type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)} /></label>
        <p className="muted wide">It is indexed in the background and becomes active when indexing finishes{f.supersedes_id ? "; the old version is retired at that moment" : ""}.</p>
        <div className="buttons"><button className="primary" disabled={send.isPending || !file || f.allowed_roles.length === 0}>Upload</button></div>
        {send.isError && <p className="error wide">{errorText(send.error)}</p>}
        {send.isSuccess && <p className="wide" role="status">Uploaded. Indexing…</p>}
      </form>
    </details>
  );
}

/** The HR manager asks readers to confirm a policy: optionally by a date, and optionally by e-signature instead of a click. */
function AskConfirm({ doc, onDone }: { doc: PolicyDoc; onDone: () => void }) {
  const qc = useQueryClient();
  const [due, setDue] = useState(doc.ack_due_on ?? "");
  const [signature, setSignature] = useState(doc.ack_signature);
  const save = useMutation({
    mutationFn: (on: boolean) => api.requireAck(doc.id, on, on ? due || null : null, on && signature),
    onSuccess: () => { ["library", "dashboard"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); onDone(); },
  });
  return (
    <section>
      <h3>Confirming "{doc.title}"</h3>
      <form className="form" onSubmit={(e) => { e.preventDefault(); if (doc.requires_ack || window.confirm(`Ask everyone who may read "${doc.title}" to confirm it? They are notified now.`)) save.mutate(true); }}>
        <label>Confirm by (optional)<input type="date" min={isoDay(new Date())} value={due} onChange={(e) => setDue(e.target.value)} /></label>
        <label className="check wide"><input type="checkbox" checked={signature} onChange={(e) => setSignature(e.target.checked)} /> Ask for an e-signature (typed name and a one-time code) instead of a click</label>
        <div className="buttons wide">
          <button className="primary" disabled={save.isPending}>{doc.requires_ack ? "Save" : "Ask readers to confirm"}</button>
          {doc.requires_ack && <button type="button" disabled={save.isPending} onClick={() => save.mutate(false)}>Stop asking to confirm</button>}
          <button type="button" onClick={onDone}>Close</button>
        </div>
        {save.isError && <p className="error wide">{errorText(save.error)}</p>}
      </form>
    </section>
  );
}

/** Who has confirmed a policy, and who has not yet. */
function Acks({ id }: { id: number }) {
  const q = useQuery({ queryKey: ["library", "acks", id], queryFn: () => api.ackStatus(id) });
  if (q.isPending) return <p className="muted">Loading…</p>;
  if (q.isError) return <p className="error">{errorText(q.error)}</p>;
  const a = q.data;
  return (
    <section>
      <h3>{a.title} v{a.version}: {a.acknowledged} of {a.expected} confirmed {a.overdue && <span className="error">Overdue</span>}</h3>
      {(a.ack_due_on || a.ack_signature) && <p className="muted">{a.ack_due_on && `Confirm by ${a.ack_due_on}. `}{a.ack_signature && "By e-signature."}</p>}
      {a.pending.length > 0 && (
        <table className="grid"><thead><tr><th>Not confirmed yet</th><th>Department</th></tr></thead>
          <tbody>{a.pending.map((p) => <tr key={p.employee_code}><td>{p.full_name} <span className="muted">{p.employee_code}</span></td><td>{p.department ?? "—"}</td></tr>)}</tbody></table>
      )}
    </section>
  );
}
