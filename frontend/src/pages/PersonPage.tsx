import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Me, Profile } from "../types";
import { Development } from "./Development";
import JobHistorySection from "./JobHistorySection";
import PaymentDetailsSection from "./PaymentDetailsSection";
import PersonActions, { personActionsFor } from "./PersonActions";
import SalarySection from "./SalarySection";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import { Status } from "../components/ui/StatusBadge";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

/** Shows a group of facts; codes such as "full_time" are made readable, empty values become a dash. */
function Facts({ data }: { data: Record<string, string | null> }) {
  return <dl className="facts">{Object.entries(data).map(([k, v]) => <div key={k}><dt>{humanize(k)}</dt><dd>{v ?? "—"}</dd></div>)}</dl>;
}

export default function PersonPage({ user }: { user: Me }) {
  const { code = "" } = useParams();
  const q = useQuery({ queryKey: ["person", code], queryFn: () => api.person(code) });
  if (q.isPending) return <div className="page"><PageHeader back={{ to: "/people", label: "People" }} title="Person" /><Loading /></div>;
  if (q.isError) return <div className="page"><PageHeader back={{ to: "/people", label: "People" }} title="Person" /><p className="error" role="alert">{errorText(q.error)}</p></div>;
  return <Person key={q.data.employee_code} user={user} p={q.data} />;
}

function Person({ user, p }: { user: Me; p: Profile }) {
  const can = (x: string) => user.permissions.includes(x);
  const download = useMutation({ mutationFn: (d: { id: number; name: string }) => api.downloadProtected(api.documentPath(p.employee_code, d.id), d.name) });
  const [editing, setEditing] = useState(false);
  const [saved, setSaved] = useState(false);
  const showJobs = can("employee.read_all");
  const showSalary = can("compensation.read");
  const showPayment = can("payment.details");
  const showDevelopment = p.employee_code !== user.employee_code && ["performance.read_all", "performance.read_reports"].some(can);
  const showActions = Object.values(personActionsFor(user, p)).some(Boolean);
  const tabs: Tab[] = [
    { id: "overview", label: "Overview" },
    ...(p.history || showJobs ? [{ id: "history", label: "Job history" }] : []),
    ...(p.documents ? [{ id: "documents", label: "Documents" }] : []),
    ...(showSalary || showPayment ? [{ id: "pay", label: "Pay" }] : []),
    ...(showDevelopment ? [{ id: "development", label: "Development" }] : []),
    ...(showActions ? [{ id: "actions", label: "Actions" }] : []),
  ];
  const [tab, setTab] = useTab(tabs.map((t) => t.id));

  return (
    <div className="page">
      <PageHeader back={{ to: "/people", label: "People" }} title={p.full_name}
        meta={<>{p.employment?.status && <Status value={p.employment.status} />}{p.employee_code && <span className="ui-num">{p.employee_code}</span>}{p.designation && <span>{p.designation}</span>}{p.department && <span>{p.department}</span>}</>}
        actions={can("employee.update") && <button onClick={() => { setSaved(false); setEditing(true); }}>Correct details</button>} />
      {saved && <p className="ui-callout info" role="status">Details saved.</p>}
      <Tabs tabs={tabs} active={tab} onChange={setTab} label="Person sections">
        {tab === "overview" && (
          <>
            <section aria-labelledby="contact-title">
              <h3 id="contact-title">Contact and reporting</h3>
              <Facts data={{ email: p.email, manager: p.manager ? `${p.manager} (${p.manager_code})` : null, work_location: p.work_location }} />
            </section>
            {p.employment && <section aria-labelledby="employment-title"><h3 id="employment-title">Employment</h3>
              <Facts data={{ ...p.employment, status: humanize(p.employment.status ?? ""), employment_type: humanize(p.employment.employment_type ?? "") }} /></section>}
            {p.personal && <section aria-labelledby="personal-title"><h3 id="personal-title">Personal</h3><Facts data={p.personal} /></section>}
            {p.restricted && <section aria-labelledby="restricted-title"><h3 id="restricted-title">Identity and bank</h3>
              <p className="ui-help">Shown masked. The full numbers are stored encrypted.</p><Facts data={p.restricted} /></section>}
            {p.direct_reports.length > 0 && (
              <section aria-labelledby="reports-title">
                <h3 id="reports-title">Direct reports <span className="muted ui-num">({p.direct_reports.length})</span></h3>
                <ul>{p.direct_reports.map((r) => <li key={r.employee_code}><Link to={`/people/${r.employee_code}`}>{r.full_name}</Link> <span className="muted ui-num">{r.employee_code}</span></li>)}</ul>
              </section>
            )}
          </>
        )}
        {tab === "history" && (
          <>
            {p.history && (
              <section aria-labelledby="changes-title">
                <h3 id="changes-title">Changes</h3>
                {p.history.length === 0 ? <EmptyState title="No changes recorded" /> : (
                  <div className="table-wrap"><table className="grid"><thead><tr><th>Date</th><th>Event</th><th>From</th><th>To</th><th>Note</th></tr></thead>
                    <tbody>{p.history.map((h, i) => (
                      <tr key={i}><td>{h.effective_date}</td><td>{humanize(h.event ?? "")}</td>
                        <td>{[h.from_department, h.from_designation].filter(Boolean).join(", ")}</td><td>{[h.to_department, h.to_designation].filter(Boolean).join(", ")}</td><td>{h.note ?? ""}</td></tr>
                    ))}</tbody></table></div>
                )}
              </section>
            )}
            {showJobs && <JobHistorySection code={p.employee_code} />}
          </>
        )}
        {tab === "documents" && p.documents && (
          <section aria-labelledby="docs-title">
            <h3 id="docs-title">Documents</h3>
            {download.isError && <p className="error" role="alert">{errorText(download.error)}</p>}
            {p.documents.length === 0 ? <EmptyState title="No documents recorded" /> : (
              <div className="table-wrap"><table className="grid"><thead><tr><th>Document</th><th>Status</th><th>Expires</th><th><span className="sr-only">Actions</span></th></tr></thead>
                <tbody>{p.documents.map((d) => (
                  <tr key={d.id}><td>{humanize(d.doc_type ?? "")}</td><td><Status value={d.status} /></td><td>{d.expires_on ?? "—"}</td>
                    <td className="actions">{d.file_name && <button disabled={download.isPending} onClick={() => download.mutate({ id: Number(d.id), name: d.file_name as string })}
                      aria-label={`Download ${humanize(d.doc_type ?? "document")}`}>Download</button>}</td></tr>
                ))}</tbody></table></div>
            )}
            {can("employee.update") && <p className="ui-help">To add or replace a document, use Add a document under Actions.</p>}
          </section>
        )}
        {tab === "pay" && (
          <>
            {showSalary && <SalarySection user={user} code={p.employee_code} />}
            {showPayment && <PaymentDetailsSection code={p.employee_code} self={p.employee_code === user.employee_code} />}
          </>
        )}
        {tab === "development" && showDevelopment &&
          <Development user={user} code={p.employee_code} department={p.department}
            canPromote={["active", "probation", undefined].includes(p.status ?? p.employment?.status ?? undefined) &&
              (user.permissions.includes("performance.read_all") || p.manager_code === user.employee_code)} />}
        {tab === "actions" && <PersonActions user={user} person={p} />}
      </Tabs>
      {can("employee.update") && (
        <Drawer open={editing} title="Correct details" onClose={() => setEditing(false)}>
          <EditForm person={p} onSaved={() => { setEditing(false); setSaved(true); }} />
        </Drawer>
      )}
    </div>
  );
}

/** Plain corrections only. Department, designation, manager and status change through transfer, promotion and exit workflows. */
function EditForm({ person, onSaved }: { person: Profile; onSaved: () => void }) {
  const qc = useQueryClient();
  const lists = useQuery({ queryKey: ["masterdata"], queryFn: api.masterData });
  const [form, setForm] = useState({
    full_name: person.full_name, phone: person.personal?.phone ?? "", work_location: person.work_location ?? "",
    shift_id: "", probation_end: person.employment?.probation_end ?? "", contract_end: person.employment?.contract_end ?? "",
  });
  const save = useMutation({
    // empty fields are not sent: they mean "leave as it is"
    mutationFn: () => api.editEmployee(person.employee_code, Object.fromEntries(Object.entries({ ...form, shift_id: form.shift_id ? Number(form.shift_id) : "" }).filter(([, v]) => v !== ""))),
    onSuccess: (r) => { qc.setQueryData(["person", person.employee_code], r); qc.invalidateQueries({ queryKey: ["people"] }); onSaved(); },
  });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
      <p className="ui-help">Department, designation, manager and status change through a transfer, promotion or exit, which needs an approval.</p>
      <label>Full name<input required minLength={2} maxLength={100} value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} /></label>
      <label>Phone<input required minLength={7} maxLength={30} value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></label>
      <label>Work location<input required minLength={2} maxLength={30} value={form.work_location} onChange={(e) => setForm({ ...form, work_location: e.target.value })} /></label>
      <label>Shift<select value={form.shift_id} onChange={(e) => setForm({ ...form, shift_id: e.target.value })}>
        <option value="">{person.employment?.shift ? `Keep ${person.employment.shift}` : "Keep as it is"}</option>
        {lists.data?.shifts.map((s) => <option key={s.id} value={s.id}>{s.name} ({s.start_time} to {s.end_time})</option>)}</select></label>
      <label>Probation ends<input type="date" value={form.probation_end} onChange={(e) => setForm({ ...form, probation_end: e.target.value })} /></label>
      <label>Contract ends<input type="date" value={form.contract_end} onChange={(e) => setForm({ ...form, contract_end: e.target.value })} /></label>
      <div className="buttons"><button className="primary" disabled={save.isPending}>Save the corrections</button></div>
      {save.isError && <p className="error" role="alert">{errorText(save.error)}</p>}
    </form>
  );
}
