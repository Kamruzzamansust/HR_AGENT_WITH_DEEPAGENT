import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText } from "../format";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import StatusBadge, { Status } from "../components/ui/StatusBadge";

const MAX_FILE = 5 * 1024 * 1024;
const asBase64 = (file: File) => new Promise<string>((resolve, reject) => {
  const r = new FileReader();
  r.onload = () => resolve(String(r.result).split(",", 2)[1] ?? "");
  r.onerror = () => reject(r.error);
  r.readAsDataURL(file);
});

/** The employee's courses: ask for one from the catalogue (the manager approves), and upload a certificate for a course taken. */
export default function Courses() {
  const qc = useQueryClient();
  const catalogue = useQuery({ queryKey: ["courses"], queryFn: api.courseCatalogue });
  const mine = useQuery({ queryKey: ["courses", "mine"], queryFn: api.myTraining });
  const [asking, setAsking] = useState<{ id: number; name: string } | null>(null);
  const [uploading, setUploading] = useState<{ id: number; name: string; has: boolean } | null>(null);
  const [msg, setMsg] = useState("");
  const [reason, setReason] = useState("");
  const enrol = useMutation({
    mutationFn: (id: number) => api.requestEnrolment(id, reason.trim()),
    onSuccess: (r) => { setAsking(null); setReason(""); setMsg(`Sent to ${r.approver} for approval (request #${r.approval_id}).`); qc.invalidateQueries({ queryKey: ["courses"] }); },
  });
  const download = useMutation({ mutationFn: (id: number) => api.downloadProtected(api.certificatePath(id), `certificate-${id}`) });
  return (
    <>
      {msg && <p className="ui-callout info" role="status">{msg}</p>}
      <section aria-labelledby="mycourses-title">
        <h3 id="mycourses-title">My courses</h3>
        {download.isError && <p className="error" role="alert">{errorText(download.error)}</p>}
        {mine.isPending ? <Loading /> : mine.isError ? <p className="error" role="alert">{errorText(mine.error)}</p> : mine.data.length === 0 ? <EmptyState title="No courses yet">Ask to take one from the catalogue below.</EmptyState> : (
          <div className="table-wrap"><table className="grid"><thead><tr><th>Course</th><th>Status</th><th>Due</th><th>Certificate</th><th><span className="sr-only">Actions</span></th></tr></thead>
            <tbody>{mine.data.map((t) => (
              <tr key={t.record_id}><td>{t.programme}</td><td><Status value={t.status} /></td><td className="ui-num">{t.due_date}</td>
                <td>{t.has_certificate ? <span className="badges"><StatusBadge tone="good">Uploaded</StatusBadge>{t.certificate_expires && <span className="muted ui-num">Valid to {t.certificate_expires}</span>}</span> : <span className="muted">None</span>}</td>
                <td className="actions"><span className="row-actions">
                  {t.has_certificate && <button disabled={download.isPending} onClick={() => download.mutate(t.record_id)} aria-label={`Download the certificate for ${t.programme}`}>Download</button>}
                  <button onClick={() => { setMsg(""); setUploading({ id: t.record_id, name: t.programme, has: t.has_certificate }); }} aria-label={`${t.has_certificate ? "Replace" : "Upload"} the certificate for ${t.programme}`}>
                    {t.has_certificate ? "Replace certificate" : "Upload certificate"}</button>
                </span></td></tr>
            ))}</tbody></table></div>
        )}
      </section>
      <section aria-labelledby="catalogue-title">
        <h3 id="catalogue-title">Course catalogue</h3>
        {catalogue.isPending ? <Loading /> : catalogue.isError ? <p className="error" role="alert">{errorText(catalogue.error)}</p> : catalogue.data.length === 0 ? <EmptyState title="No courses in the catalogue" /> : (
          <div className="table-wrap"><table className="grid"><thead><tr><th>Course</th><th>Category</th><th className="num">Hours</th><th className="num">Cost (BDT)</th><th><span className="sr-only">Actions</span></th></tr></thead>
            <tbody>{catalogue.data.map((c) => (
              <tr key={c.program_id}>
                <td>{c.name}{c.provider && <div className="muted small">{c.provider}</div>}</td>
                <td><span className="badges">{c.category}{c.mandatory && <StatusBadge tone="warn">Mandatory</StatusBadge>}</span></td>
                <td className="num">{c.duration_hours}</td><td className="num">{c.cost.toLocaleString()}</td>
                <td className="actions">{c.my_status ? <Status value={c.my_status} />
                  : <button onClick={() => { enrol.reset(); setMsg(""); setAsking({ id: c.program_id, name: c.name }); }} aria-label={`Ask to take ${c.name}`}>Ask to take it</button>}</td>
              </tr>
            ))}</tbody></table></div>
        )}
      </section>
      <Drawer open={!!asking} title={asking ? `Ask to take ${asking.name}` : ""} onClose={() => setAsking(null)}>
        {asking && (
          <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); enrol.mutate(asking.id); }}>
            <label className="wide">How it helps your work<input required minLength={3} maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} /></label>
            <p className="ui-help wide">Your manager approves the request.</p>
            <div className="buttons wide"><button className="primary" disabled={enrol.isPending}>Send the request</button></div>
            {enrol.isError && <p className="error wide" role="alert">{errorText(enrol.error)}</p>}
          </form>
        )}
      </Drawer>
      <Drawer open={!!uploading} title={uploading ? `Certificate for ${uploading.name}` : ""} onClose={() => setUploading(null)}>
        {uploading && <Certificate key={uploading.id} recordId={uploading.id} has={uploading.has} onUploaded={() => { setUploading(null); setMsg("Certificate uploaded."); }} />}
      </Drawer>
    </>
  );
}

function Certificate({ recordId, has, onUploaded }: { recordId: number; has: boolean; onUploaded: () => void }) {
  const qc = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [until, setUntil] = useState("");
  const upload = useMutation({
    mutationFn: async () => {
      if (!file) throw new Error("Choose a file.");
      if (file.size > MAX_FILE) throw new Error("The file must be 5 MB or smaller.");
      return api.uploadCertificate(recordId, await asBase64(file), until || undefined);
    },
    onSuccess: () => { setFile(null); qc.invalidateQueries({ queryKey: ["courses"] }); onUploaded(); },
  });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); upload.mutate(); }}>
      <label className="wide">Certificate file (PDF, PNG or JPEG, up to 5 MB)
        <input type="file" accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg" onChange={(e) => setFile(e.target.files?.[0] ?? null)} /></label>
      <label>Expires (optional)<input type="date" value={until} onChange={(e) => setUntil(e.target.value)} /></label>
      <div className="buttons wide"><button className="primary" disabled={!file || upload.isPending}>{has ? "Replace the certificate" : "Upload the certificate"}</button></div>
      {upload.isError && <p className="error wide" role="alert">{errorText(upload.error)}</p>}
    </form>
  );
}
