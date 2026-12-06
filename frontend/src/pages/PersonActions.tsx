import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize, isoDay } from "../format";
import type { Me, Profile, TerminationReason } from "../types";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";

type Form = "" | "upload" | "transfer" | "exit" | "terminate";

/** Which of the person-page actions the viewer has; the same checks PersonActions uses, so the page can hide an empty Actions tab. */
export function personActionsFor(user: Me, person: Profile) {
  const can = (p: string) => user.permissions.includes(p);
  const working = ["active", "probation"].includes(person.employment?.status ?? "");
  return {
    upload: can("employee.update"),
    assets: can("asset.manage"),
    onboarding: can("lifecycle.start_onboarding") && person.employment?.status === "onboarding",
    terminate: can("lifecycle.request_termination") && person.manager_code === user.employee_code
      && ["active", "probation"].includes(person.employment?.status ?? person.status ?? ""),
    propose: can("lifecycle.propose") && working,
  };
}

/** What HR can do from a person's page. Every action is checked again on the server; transfers and exits become approval requests. */
export default function PersonActions({ user, person }: { user: Me; person: Profile }) {
  const a = personActionsFor(user, person);
  const code = person.employee_code;
  const [open, setOpen] = useState<Form>("");
  const [note, setNote] = useState("");
  const [sent, setSent] = useState<Form[]>([]); // a proposal sent from this page is not offered again until the page reloads
  const done = (form: Form, msg: string) => { setOpen(""); setNote(msg); if (form !== "upload") setSent((s) => [...s, form]); };
  const show = (form: Form) => { setNote(""); setOpen(form); };
  const offer = (form: Form) => !sent.includes(form);
  const anyButton = a.upload || (a.propose && (offer("transfer") || offer("exit"))) || (a.terminate && offer("terminate"));
  return (
    <section aria-labelledby="actions-title">
      <div className="row-head">
        <h3 id="actions-title">Actions</h3>
        {anyButton && (
          <div className="buttons">
            {a.upload && <button onClick={() => show("upload")}>Add a document</button>}
            {a.propose && offer("transfer") && <button onClick={() => show("transfer")}>Propose a transfer</button>}
            {a.propose && offer("exit") && <button onClick={() => show("exit")}>Record a resignation</button>}
            {a.terminate && offer("terminate") && <button onClick={() => show("terminate")}>Ask HR to end this employment</button>}
          </div>
        )}
      </div>
      {(a.propose || a.terminate) && <p className="ui-help">Transfers, resignations and terminations become requests; nothing changes until they are approved.</p>}
      {note && <p className="ui-callout info" role="status">{note}</p>}
      {a.onboarding && <StartOnboarding code={code} />}
      {a.assets && <HeldAssets code={code} />}
      <Drawer open={open === "upload"} title="Add a document" onClose={() => setOpen("")}>
        <UploadDocument code={code} onDone={(m) => done("upload", m)} />
      </Drawer>
      <Drawer open={open === "transfer"} title="Propose a transfer" onClose={() => setOpen("")}>
        <ProposeTransfer code={code} onDone={(m) => done("transfer", m)} />
      </Drawer>
      <Drawer open={open === "exit"} title="Record a resignation" onClose={() => setOpen("")}>
        <ProposeExit code={code} onDone={(m) => done("exit", m)} />
      </Drawer>
      <Drawer open={open === "terminate"} title="Ask HR to end this employment" onClose={() => setOpen("")}>
        <RequestTermination code={code} onDone={(m) => done("terminate", m)} />
      </Drawer>
    </section>
  );
}

function useRefresh(code: string) {
  const qc = useQueryClient();
  return () => ["person", "workflows", "approvals", "dashboard"].forEach((k) => qc.invalidateQueries({ queryKey: k === "person" ? [k, code] : [k] }));
}

function UploadDocument({ code, onDone }: { code: string; onDone: (msg: string) => void }) {
  const refresh = useRefresh(code);
  const [docType, setDocType] = useState("");
  const [expires, setExpires] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const up = useMutation({
    mutationFn: () => api.uploadDocument(code, docType.trim().toLowerCase(), file as File, expires || undefined),
    onSuccess: () => { refresh(); onDone(`Document "${humanize(docType.trim().toLowerCase())}" uploaded.`); },
  });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); if (file) up.mutate(); }}>
      <label>Type<input required pattern="[a-z][a-z_]{1,39}" placeholder="offer_letter" value={docType} onChange={(e) => setDocType(e.target.value)} /></label>
      <label>Expires (optional)<input type="date" value={expires} onChange={(e) => setExpires(e.target.value)} /></label>
      <label>File (PDF, JPEG or PNG, up to 5 MB)<input required type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" onChange={(e) => setFile(e.target.files?.[0] ?? null)} /></label>
      <p className="ui-help">Uploading a type that already exists replaces its file. Files are stored encrypted.</p>
      <div className="buttons"><button className="primary" disabled={up.isPending || !file}>Upload the document</button></div>
      {up.isError && <p className="error" role="alert">{errorText(up.error)}</p>}
    </form>
  );
}

function HeldAssets({ code }: { code: string }) {
  const q = useQuery({ queryKey: ["assets", "of", code], queryFn: () => api.assets({ employee_code: code }) });
  return (
    <section aria-labelledby="held-title">
      <h3 id="held-title">Assets held</h3>
      {q.isPending ? <Loading lines={2} /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p> : q.data.length === 0 ? <EmptyState title="No company assets held" /> : (
        <div className="table-wrap"><table className="grid">
          <thead><tr><th>Tag</th><th>Category</th><th>Description</th><th>Since</th></tr></thead>
          <tbody>{q.data.map((a) => (
            <tr key={a.id}><td className="ui-num">{a.asset_tag}</td><td>{humanize(a.category)}</td><td>{a.description}</td><td>{a.assigned_on}</td></tr>
          ))}</tbody>
        </table></div>
      )}
    </section>
  );
}

function StartOnboarding({ code }: { code: string }) {
  const refresh = useRefresh(code);
  const start = useMutation({ mutationFn: () => api.startOnboarding(code), onSuccess: refresh });
  return (
    <section aria-labelledby="onboarding-title" className="ui-card">
      <h3 id="onboarding-title">Onboarding</h3>
      <p className="ui-help">This person is waiting for onboarding. Starting it creates the tasks for IT, Finance, HR and Admin; when they are done, the person becomes active and can sign in.</p>
      <div className="buttons"><button className="primary" disabled={start.isPending || start.isSuccess} onClick={() => start.mutate()}>Start onboarding</button></div>
      {start.isError && <p className="error" role="alert">{errorText(start.error)}</p>}
      {start.isSuccess && <p className="ui-callout info" role="status">Onboarding started with <span className="ui-num">{start.data.tasks}</span> tasks.</p>}
    </section>
  );
}

function ProposeTransfer({ code, onDone }: { code: string; onDone: (msg: string) => void }) {
  const refresh = useRefresh(code);
  const lists = useQuery({ queryKey: ["masterdata"], queryFn: api.masterData });
  const [f, setF] = useState({ to_department_code: "", effective_date: "", to_manager_code: "" });
  const go = useMutation({
    mutationFn: () => api.proposeTransfer({ employee_code: code, ...f, to_manager_code: f.to_manager_code || undefined }),
    onSuccess: (r) => { refresh(); onDone(`Transfer request #${r.approval_id} is waiting for the HR manager.`); },
  });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
      <label>To department<select required value={f.to_department_code} onChange={(e) => setF({ ...f, to_department_code: e.target.value })}>
        <option value="">Choose…</option>{lists.data?.departments.map((d) => <option key={d.code} value={d.code}>{d.name}</option>)}</select></label>
      <label>From<input required type="date" min={isoDay(new Date())} value={f.effective_date} onChange={(e) => setF({ ...f, effective_date: e.target.value })} /></label>
      <label>New manager's code (optional)<input pattern="EMP-[0-9]{1,6}" placeholder="EMP-012" value={f.to_manager_code} onChange={(e) => setF({ ...f, to_manager_code: e.target.value.trim().toUpperCase() })} /></label>
      <div className="buttons"><button className="primary" disabled={go.isPending}>Send to the HR manager</button></div>
      {go.isError && <p className="error" role="alert">{errorText(go.error)}</p>}
    </form>
  );
}

function ProposeExit({ code, onDone }: { code: string; onDone: (msg: string) => void }) {
  const refresh = useRefresh(code);
  const [f, setF] = useState({ resignation_date: "", last_working_day: "" });
  const go = useMutation({
    mutationFn: () => api.proposeOffboarding({ employee_code: code, resignation_date: f.resignation_date, last_working_day: f.last_working_day || undefined }),
    onSuccess: (r) => { refresh(); onDone(`Resignation request #${r.approval_id} is waiting for the HR manager. Last working day: ${r.last_working_day}.`); },
  });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
      <label>Resigned on<input required type="date" max={isoDay(new Date())} value={f.resignation_date} onChange={(e) => setF({ ...f, resignation_date: e.target.value })} /></label>
      <label>Last working day (optional)<input type="date" value={f.last_working_day} onChange={(e) => setF({ ...f, last_working_day: e.target.value })} /></label>
      <p className="ui-help">Leave the last working day empty to have it calculated from the notice period.</p>
      <div className="buttons"><button className="primary" disabled={go.isPending}>Send to the HR manager</button></div>
      {go.isError && <p className="error" role="alert">{errorText(go.error)}</p>}
    </form>
  );
}

function RequestTermination({ code, onDone }: { code: string; onDone: (msg: string) => void }) {
  const qc = useQueryClient();
  const [f, setF] = useState({ reason: "performance" as TerminationReason, details: "", lwd: "", notice: "worked" as "worked" | "paid" });
  const go = useMutation({
    mutationFn: () => api.requestTermination({ employee_code: code, reason: f.reason, details: f.details.trim(), last_working_day: f.lwd, notice: f.notice }),
    onSuccess: (r) => { qc.invalidateQueries({ queryKey: ["terminations"] }); onDone(`Sent to HR (request #${r.id}). You can withdraw it on the Terminations page.`); },
  });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
      <p className="ui-help">HR reviews the request and the HR manager decides. Nothing changes until then; you can withdraw it on the Terminations page.</p>
      <label>Reason<select value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value as TerminationReason })}>
        {(["performance", "misconduct", "redundancy", "other"] as const).map((r) => <option key={r} value={r}>{humanize(r)}</option>)}</select></label>
      <label>Last working day<input required type="date" value={f.lwd} onChange={(e) => setF({ ...f, lwd: e.target.value })} /></label>
      <label>Notice<select value={f.notice} onChange={(e) => setF({ ...f, notice: e.target.value as "worked" | "paid" })}>
        <option value="worked">Worked</option><option value="paid">Paid in lieu</option></select></label>
      <label>What happened (facts, dates, warnings given)<textarea required minLength={20} maxLength={2000} rows={5} value={f.details} onChange={(e) => setF({ ...f, details: e.target.value })} /></label>
      <div className="buttons"><button className="primary" disabled={go.isPending}>Send to HR</button></div>
      {go.isError && <p className="error" role="alert">{errorText(go.error)}</p>}
    </form>
  );
}
