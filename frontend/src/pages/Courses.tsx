import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";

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
  const [asking, setAsking] = useState<number | null>(null);
  const [reason, setReason] = useState("");
  const enrol = useMutation({
    mutationFn: (id: number) => api.requestEnrolment(id, reason.trim()),
    onSuccess: () => { setAsking(null); setReason(""); qc.invalidateQueries({ queryKey: ["courses"] }); },
  });
  return (
    <>
      <section>
        <h3>My courses</h3>
        {mine.data?.length === 0 && <p className="muted">No courses yet.</p>}
        {mine.data && mine.data.length > 0 && (
          <table className="grid"><thead><tr><th>Course</th><th>Status</th><th>Due</th><th>Certificate</th></tr></thead>
            <tbody>{mine.data.map((t) => (
              <tr key={t.record_id}><td>{t.programme}</td><td>{humanize(t.status)}</td><td>{t.due_date}</td>
                <td><Certificate recordId={t.record_id} has={t.has_certificate} expires={t.certificate_expires} /></td></tr>
            ))}</tbody></table>
        )}
      </section>
      <section>
        <h3>Course catalogue</h3>
        {enrol.isSuccess && <p role="status">Sent to {enrol.data.approver} for approval (#{enrol.data.approval_id}).</p>}
        {catalogue.isError && <p className="error">{errorText(catalogue.error)}</p>}
        {catalogue.data && (
          <table className="grid"><thead><tr><th>Course</th><th>Category</th><th>Hours</th><th>Cost (BDT)</th><th></th></tr></thead>
            <tbody>{catalogue.data.map((c) => (
              <tr key={c.program_id}>
                <td>{c.name}{c.provider && <div className="muted small">{c.provider}</div>}</td><td>{c.category}{c.mandatory && " · mandatory"}</td>
                <td>{c.duration_hours}</td><td>{c.cost.toLocaleString()}</td>
                <td>{c.my_status ? <span className="muted">{humanize(c.my_status)}</span> : asking === c.program_id ? (
                  <form className="inline-form" onSubmit={(e) => { e.preventDefault(); enrol.mutate(c.program_id); }}>
                    <label>How it helps your work<input required minLength={3} maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} /></label>
                    <button className="primary" disabled={enrol.isPending}>Ask</button><button type="button" onClick={() => setAsking(null)}>Cancel</button>
                    {enrol.isError && <span className="error"> {errorText(enrol.error)}</span>}
                  </form>
                ) : <button onClick={() => { enrol.reset(); setAsking(c.program_id); }}>Ask to take it</button>}</td>
              </tr>
            ))}</tbody></table>
        )}
      </section>
    </>
  );
}

function Certificate({ recordId, has, expires }: { recordId: number; has: boolean; expires: string | null }) {
  const qc = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [until, setUntil] = useState("");
  const [msg, setMsg] = useState("");
  const upload = useMutation({
    mutationFn: async () => {
      if (!file) throw new Error("Choose a file.");
      if (file.size > MAX_FILE) throw new Error("The file must be 5 MB or smaller.");
      return api.uploadCertificate(recordId, await asBase64(file), until || undefined);
    },
    onSuccess: () => { setFile(null); setMsg("Uploaded."); qc.invalidateQueries({ queryKey: ["courses"] }); },
  });
  const download = useMutation({ mutationFn: () => api.downloadProtected(api.certificatePath(recordId), `certificate-${recordId}`) });
  return (
    <div>
      {has && <button className="link" disabled={download.isPending} onClick={() => download.mutate()}>Download</button>}
      {has && expires && <span className="muted small"> · valid to {expires}</span>}
      {download.isError && <span className="error"> {errorText(download.error)}</span>}
      <form className="inline-form" onSubmit={(e) => { e.preventDefault(); upload.mutate(); }}>
        <input type="file" accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg" aria-label="Certificate file" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        <label>Expires (optional)<input type="date" value={until} onChange={(e) => setUntil(e.target.value)} /></label>
        <button disabled={!file || upload.isPending}>{has ? "Replace" : "Upload"}</button>
        {upload.isError && <span className="error"> {errorText(upload.error)}</span>}
        {msg && <span role="status"> {msg}</span>}
      </form>
    </div>
  );
}
