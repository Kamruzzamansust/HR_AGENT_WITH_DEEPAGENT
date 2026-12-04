import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Me, Profile } from "../types";
import { Development } from "./Development";
import JobHistorySection from "./JobHistorySection";
import PaymentDetailsSection from "./PaymentDetailsSection";
import PersonActions from "./PersonActions";
import SalarySection from "./SalarySection";

/** Shows a group of facts; codes such as "full_time" are made readable, empty values become a dash. */
function Facts({ data }: { data: Record<string, string | null> }) {
  return <dl className="facts">{Object.entries(data).map(([k, v]) => <div key={k}><dt>{humanize(k)}</dt><dd>{v ?? "—"}</dd></div>)}</dl>;
}

export default function PersonPage({ user }: { user: Me }) {
  const { code = "" } = useParams();
  const q = useQuery({ queryKey: ["person", code], queryFn: () => api.person(code) });
  const download = useMutation({ mutationFn: (d: { id: number; name: string }) => api.downloadProtected(api.documentPath(code, d.id), d.name) });
  if (q.isPending) return <div className="page"><p className="muted">Loading…</p></div>;
  if (q.isError) return <div className="page"><p className="error">{errorText(q.error)}</p><Link to="/people">Back to people</Link></div>;
  const p = q.data;

  return (
    <div className="page">
      <p><Link to="/people">← People</Link></p>
      <h2>{p.full_name}</h2>
      <p className="muted">{[p.employee_code, p.designation, p.department].filter(Boolean).join(" · ")}</p>
      <Facts data={{ email: p.email, manager: p.manager ? `${p.manager} (${p.manager_code})` : null, work_location: p.work_location }} />
      {p.employment && <section><h3>Employment</h3><Facts data={{ ...p.employment, status: humanize(p.employment.status ?? ""), employment_type: humanize(p.employment.employment_type ?? "") }} /></section>}
      {p.personal && <section><h3>Personal</h3><Facts data={p.personal} /></section>}
      {p.restricted && <section><h3>Identity and bank (masked)</h3><Facts data={p.restricted} /></section>}
      {p.history && (
        <section><h3>History</h3>
          {p.history.length === 0 ? <p className="muted">No changes recorded.</p> : (
            <table className="grid"><thead><tr><th>Date</th><th>Event</th><th>From</th><th>To</th><th>Note</th></tr></thead>
              <tbody>{p.history.map((h, i) => (
                <tr key={i}><td>{h.effective_date}</td><td>{humanize(h.event ?? "")}</td>
                  <td>{[h.from_department, h.from_designation].filter(Boolean).join(", ")}</td><td>{[h.to_department, h.to_designation].filter(Boolean).join(", ")}</td><td>{h.note ?? ""}</td></tr>
              ))}</tbody></table>
          )}
        </section>
      )}
      {p.documents && (
        <section><h3>Documents</h3>
          {p.documents.length === 0 ? <p className="muted">None recorded.</p> : (
            <table className="grid"><thead><tr><th>Document</th><th>Status</th><th>Expires</th><th>File</th></tr></thead>
              <tbody>{p.documents.map((d) => (
                <tr key={d.id}><td>{humanize(d.doc_type ?? "")}</td><td>{humanize(d.status ?? "")}</td><td>{d.expires_on ?? ""}</td>
                  <td>{d.file_name && <button disabled={download.isPending} onClick={() => download.mutate({ id: Number(d.id), name: d.file_name as string })}>Download</button>}</td></tr>
              ))}</tbody></table>
          )}
          {download.isError && <p className="error">{errorText(download.error)}</p>}
        </section>
      )}
      {p.direct_reports.length > 0 && (
        <section><h3>Direct reports</h3>
          <ul>{p.direct_reports.map((r) => <li key={r.employee_code}><Link to={`/people/${r.employee_code}`}>{r.full_name}</Link> <span className="muted">{r.employee_code}</span></li>)}</ul>
        </section>
      )}
      {user.permissions.includes("employee.read_all") && <JobHistorySection code={p.employee_code} />}
      {user.permissions.includes("compensation.read") && <SalarySection user={user} code={p.employee_code} />}
      {user.permissions.includes("payment.details") && <PaymentDetailsSection code={p.employee_code} self={p.employee_code === user.employee_code} />}
      {p.employee_code !== user.employee_code && ["performance.read_all", "performance.read_reports"].some((x) => user.permissions.includes(x)) &&
        <Development user={user} code={p.employee_code} department={p.department}
          canPromote={["active", "probation", undefined].includes(p.status ?? p.employment?.status ?? undefined) &&
            (user.permissions.includes("performance.read_all") || p.manager_code === user.employee_code)} />}
      <PersonActions user={user} person={p} />
      {user.permissions.includes("employee.update") && <EditForm key={JSON.stringify([p.full_name, p.work_location, p.personal, p.employment])} person={p} />}
    </div>
  );
}

/** Plain corrections only. Department, designation, manager and status change through transfer, promotion and exit workflows. */
function EditForm({ person }: { person: Profile }) {
  const qc = useQueryClient();
  const lists = useQuery({ queryKey: ["masterdata"], queryFn: api.masterData });
  const [form, setForm] = useState({
    full_name: person.full_name, phone: person.personal?.phone ?? "", work_location: person.work_location ?? "",
    shift_id: "", probation_end: person.employment?.probation_end ?? "", contract_end: person.employment?.contract_end ?? "",
  });
  const save = useMutation({
    // empty fields are not sent: they mean "leave as it is"
    mutationFn: () => api.editEmployee(person.employee_code, Object.fromEntries(Object.entries({ ...form, shift_id: form.shift_id ? Number(form.shift_id) : "" }).filter(([, v]) => v !== ""))),
    onSuccess: (r) => { qc.setQueryData(["person", person.employee_code], r); qc.invalidateQueries({ queryKey: ["people"] }); },
  });
  return (
    <section>
      <h3>Correct details</h3>
      <form className="form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
        <label>Full name<input required minLength={2} maxLength={100} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></label>
        <label>Phone<input required minLength={7} maxLength={30} value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></label>
        <label>Work location<input required minLength={2} maxLength={30} value={form.work_location} onChange={(e) => setForm({ ...form, work_location: e.target.value })} /></label>
        <label>Shift<select value={form.shift_id} onChange={(e) => setForm({ ...form, shift_id: e.target.value })}>
          <option value="">{person.employment?.shift ? `Keep ${person.employment.shift}` : "Keep as it is"}</option>
          {lists.data?.shifts.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.start_time}–{s.end_time})</option>)}</select></label>
        <label>Probation ends<input type="date" value={form.probation_end} onChange={(e) => setForm({ ...form, probation_end: e.target.value })} /></label>
        <label>Contract ends<input type="date" value={form.contract_end} onChange={(e) => setForm({ ...form, contract_end: e.target.value })} /></label>
        <div className="buttons"><button className="primary" disabled={save.isPending}>Save</button></div>
        <p className="muted wide">Department, designation, manager and status change through a transfer, promotion or exit, which needs an approval.</p>
      </form>
      {save.isError && <p className="error">{errorText(save.error)}</p>}
      {save.isSuccess && <p role="status">Saved.</p>}
    </section>
  );
}
