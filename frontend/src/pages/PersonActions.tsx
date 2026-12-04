import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize, isoDay } from "../format";
import type { Me, Profile, TerminationReason } from "../types";

/** What HR can do from a person's page. Every action is checked again on the server; transfers and exits become approval requests. */
export default function PersonActions({ user, person }: { user: Me; person: Profile }) {
  const can = (p: string) => user.permissions.includes(p);
  return (
    <>
      {can("employee.update") && <UploadDocument code={person.employee_code} />}
      {can("asset.manage") && <HeldAssets code={person.employee_code} />}
      {can("lifecycle.start_onboarding") && person.employment?.status === "onboarding" && <StartOnboarding code={person.employee_code} />}
      {can("lifecycle.request_termination") && person.manager_code === user.employee_code && ["active", "probation"].includes(person.employment?.status ?? person.status ?? "") &&
        <RequestTermination code={person.employee_code} />}
      {can("lifecycle.propose") && ["active", "probation"].includes(person.employment?.status ?? "") && (
        <><ProposeTransfer code={person.employee_code} /><ProposeExit code={person.employee_code} /></>
      )}
    </>
  );
}

function useRefresh(code: string) {
  const qc = useQueryClient();
  return () => ["person", "workflows", "approvals", "dashboard"].forEach((k) => qc.invalidateQueries({ queryKey: k === "person" ? [k, code] : [k] }));
}

function UploadDocument({ code }: { code: string }) {
  const refresh = useRefresh(code);
  const [docType, setDocType] = useState("");
  const [expires, setExpires] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [inputKey, setInputKey] = useState(0);
  const up = useMutation({
    mutationFn: () => api.uploadDocument(code, docType.trim().toLowerCase(), file as File, expires || undefined),
    onSuccess: () => { setDocType(""); setExpires(""); setFile(null); setInputKey((k) => k + 1); refresh(); },
  });
  return (
    <section>
      <h3>Add a document</h3>
      <form className="form" onSubmit={(e) => { e.preventDefault(); if (file) up.mutate(); }}>
        <label>Type<input required pattern="[a-z][a-z_]{1,39}" placeholder="offer_letter" value={docType} onChange={(e) => setDocType(e.target.value)} /></label>
        <label>Expires (optional)<input type="date" value={expires} onChange={(e) => setExpires(e.target.value)} /></label>
        <label>File (PDF, JPEG or PNG, up to 5 MB)<input key={inputKey} required type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" onChange={(e) => setFile(e.target.files?.[0] ?? null)} /></label>
        <div className="buttons"><button className="primary" disabled={up.isPending || !file}>Upload</button></div>
        <p className="muted wide">Uploading a type that already exists replaces its file. Files are stored encrypted.</p>
        {up.isError && <p className="error wide">{errorText(up.error)}</p>}
        {up.isSuccess && <p className="wide" role="status">Uploaded.</p>}
      </form>
    </section>
  );
}

function HeldAssets({ code }: { code: string }) {
  const q = useQuery({ queryKey: ["assets", "of", code], queryFn: () => api.assets({ employee_code: code }) });
  return (
    <section>
      <h3>Assets held</h3>
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <p className="muted">None.</p> : (
        <ul>{q.data.map((a) => <li key={a.id}>{a.asset_tag} · {humanize(a.category)} · {a.description} <span className="muted">since {a.assigned_on}</span></li>)}</ul>
      )}
    </section>
  );
}

function StartOnboarding({ code }: { code: string }) {
  const refresh = useRefresh(code);
  const start = useMutation({ mutationFn: () => api.startOnboarding(code), onSuccess: refresh });
  return (
    <section>
      <h3>Onboarding</h3>
      <p>This person is waiting for onboarding. Starting it creates the tasks for IT, Finance, HR and Admin; when they are done, the person becomes active and can sign in.</p>
      <button className="primary" disabled={start.isPending || start.isSuccess} onClick={() => start.mutate()}>Start onboarding</button>
      {start.isError && <p className="error">{errorText(start.error)}</p>}
      {start.isSuccess && <p role="status">Started with {start.data.tasks} tasks.</p>}
    </section>
  );
}

function ProposeTransfer({ code }: { code: string }) {
  const refresh = useRefresh(code);
  const lists = useQuery({ queryKey: ["masterdata"], queryFn: api.masterData });
  const [f, setF] = useState({ to_department_code: "", effective_date: "", to_manager_code: "" });
  const go = useMutation({ mutationFn: () => api.proposeTransfer({ employee_code: code, ...f, to_manager_code: f.to_manager_code || undefined }), onSuccess: refresh });
  return (
    <section>
      <h3>Propose a transfer</h3>
      <form className="form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
        <label>To department<select required value={f.to_department_code} onChange={(e) => setF({ ...f, to_department_code: e.target.value })}>
          <option value="">Choose…</option>{lists.data?.departments.map((d) => <option key={d.code} value={d.code}>{d.name}</option>)}</select></label>
        <label>From<input required type="date" min={isoDay(new Date())} value={f.effective_date} onChange={(e) => setF({ ...f, effective_date: e.target.value })} /></label>
        <label>New manager's code (optional)<input pattern="EMP-[0-9]{1,6}" placeholder="EMP-012" value={f.to_manager_code} onChange={(e) => setF({ ...f, to_manager_code: e.target.value.trim().toUpperCase() })} /></label>
        <div className="buttons"><button disabled={go.isPending || go.isSuccess}>Send to the HR manager</button></div>
        {go.isError && <p className="error wide">{errorText(go.error)}</p>}
        {go.isSuccess && <p className="wide" role="status">Request #{go.data.approval_id} is waiting for the HR manager.</p>}
      </form>
    </section>
  );
}

function ProposeExit({ code }: { code: string }) {
  const refresh = useRefresh(code);
  const [f, setF] = useState({ resignation_date: "", last_working_day: "" });
  const go = useMutation({ mutationFn: () => api.proposeOffboarding({ employee_code: code, resignation_date: f.resignation_date, last_working_day: f.last_working_day || undefined }), onSuccess: refresh });
  return (
    <section>
      <h3>Record a resignation</h3>
      <form className="form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
        <label>Resigned on<input required type="date" max={isoDay(new Date())} value={f.resignation_date} onChange={(e) => setF({ ...f, resignation_date: e.target.value })} /></label>
        <label>Last working day (optional: notice is calculated)<input type="date" value={f.last_working_day} onChange={(e) => setF({ ...f, last_working_day: e.target.value })} /></label>
        <div className="buttons"><button disabled={go.isPending || go.isSuccess}>Send to the HR manager</button></div>
        {go.isError && <p className="error wide">{errorText(go.error)}</p>}
        {go.isSuccess && <p className="wide" role="status">Request #{go.data.approval_id} is waiting for the HR manager. Last working day: {go.data.last_working_day}.</p>}
      </form>
    </section>
  );
}

function RequestTermination({ code }: { code: string }) {
  const qc = useQueryClient();
  const [f, setF] = useState({ reason: "performance" as TerminationReason, details: "", lwd: "", notice: "worked" as "worked" | "paid" });
  const go = useMutation({
    mutationFn: () => api.requestTermination({ employee_code: code, reason: f.reason, details: f.details.trim(), last_working_day: f.lwd, notice: f.notice }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["terminations"] }),
  });
  return (
    <section>
      <h3>Ask HR to end this employment</h3>
      <p className="muted">HR reviews the request and the HR manager decides. Nothing changes until then; you can withdraw it on the Terminations page.</p>
      {go.isSuccess ? <p role="status">Sent to HR (request #{go.data.id}).</p> : (
        <form className="form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
          <label>Reason<select value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value as TerminationReason })}>
            {(["performance", "misconduct", "redundancy", "other"] as const).map((r) => <option key={r} value={r}>{humanize(r)}</option>)}</select></label>
          <label>Last working day<input required type="date" value={f.lwd} onChange={(e) => setF({ ...f, lwd: e.target.value })} /></label>
          <label>Notice<select value={f.notice} onChange={(e) => setF({ ...f, notice: e.target.value as "worked" | "paid" })}>
            <option value="worked">Worked</option><option value="paid">Paid in lieu</option></select></label>
          <label className="wide">What happened (facts, dates, warnings given)<textarea required minLength={20} maxLength={2000} rows={4} value={f.details} onChange={(e) => setF({ ...f, details: e.target.value })} /></label>
          <div className="buttons"><button className="primary" disabled={go.isPending}>Send to HR</button></div>
          {go.isError && <p className="error wide">{errorText(go.error)}</p>}
        </form>
      )}
    </section>
  );
}
