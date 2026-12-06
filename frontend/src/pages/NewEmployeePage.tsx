import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize, isoDay } from "../format";
import type { NewEmployee } from "../types";
import PageHeader from "../components/ui/PageHeader";
import { Status } from "../components/ui/StatusBadge";

const EMPTY: NewEmployee = {
  full_name: "", email: "", phone: "", gender: "female", date_of_birth: "", department_code: "", designation_id: 0, manager_code: "",
  work_location: "Dhaka", join_date: isoDay(new Date()), employment_type: "permanent", contract_end: "", nid_number: "", tin_number: "", bank_account: "",
};

export default function NewEmployeePage() {
  const qc = useQueryClient();
  const lists = useQuery({ queryKey: ["masterdata"], queryFn: api.masterData });
  const [f, setF] = useState<NewEmployee>(EMPTY);
  const set = (k: keyof NewEmployee, v: string | number) => setF((x) => ({ ...x, [k]: v }));
  const create = useMutation({
    // empty optional fields are left out rather than sent as ""
    mutationFn: () => api.createEmployee(Object.fromEntries(Object.entries(f).filter(([, v]) => v !== "")) as unknown as NewEmployee),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["people"] }); setF(EMPTY); },
  });
  const designations = lists.data?.designations.filter((d) => !d.department_code || d.department_code === f.department_code) ?? [];

  if (create.isSuccess) {
    const r = create.data;
    return (
      <div className="page">
        <PageHeader back={{ to: "/people", label: "People" }} title="Employee added"
          meta={<><span className="ui-num">{r.employee_code}</span><Status value={r.status} /></>} />
        <p className="ui-callout info" role="status"><span className="ui-num">{r.employee_code}</span> was created with status {humanize(r.status).toLowerCase()}.</p>
        {r.warnings.length > 0 && <ul className="ui-callout" role="alert">{r.warnings.map((w) => <li key={w}>{w}</li>)}</ul>}
        <section aria-labelledby="next-title" className="ui-card">
          <h3 id="next-title">Next steps</h3>
          <p>{r.next_step}</p>
          <div className="buttons">
            <Link className="button primary" to={`/people/${r.employee_code}`}>Open the record</Link>
            <button onClick={() => create.reset()}>Add another employee</button>
          </div>
        </section>
      </div>
    );
  }
  return (
    <div className="page">
      <PageHeader back={{ to: "/people", label: "People" }} title="Add an employee"
        description="The new record starts in onboarding. Starting onboarding from their page creates the tasks for IT, Finance, HR and Admin." />
      <form className="ui-card" onSubmit={(e) => { e.preventDefault(); create.mutate(); }}>
        <fieldset className="ui-fieldset">
          <legend>Person</legend>
          <div className="ui-row">
            <label>Full name<input required minLength={2} maxLength={100} value={f.full_name} onChange={(e) => set("full_name", e.target.value)} /></label>
            <label>Work email<input required type="email" maxLength={120} value={f.email} onChange={(e) => set("email", e.target.value)} /></label>
            <label>Phone<input required type="tel" minLength={7} maxLength={30} value={f.phone} onChange={(e) => set("phone", e.target.value)} /></label>
          </div>
          <div className="ui-row">
            <label>Gender<select value={f.gender} onChange={(e) => set("gender", e.target.value)}><option value="female">Female</option><option value="male">Male</option><option value="other">Other</option></select></label>
            <label>Date of birth<input required type="date" value={f.date_of_birth} onChange={(e) => set("date_of_birth", e.target.value)} /></label>
          </div>
        </fieldset>
        <fieldset className="ui-fieldset">
          <legend>Job</legend>
          <div className="ui-row">
            <label>Department
              <select required value={f.department_code} onChange={(e) => { set("department_code", e.target.value); set("designation_id", 0); }}>
                <option value="">Choose…</option>{lists.data?.departments.map((d) => <option key={d.code} value={d.code}>{d.name}</option>)}
              </select>
            </label>
            <label>Designation
              <select required value={f.designation_id || ""} onChange={(e) => set("designation_id", Number(e.target.value))}>
                <option value="">Choose…</option>{designations.map((d) => <option key={d.id} value={d.id}>{d.title}</option>)}
              </select>
            </label>
            <label>Manager's code (optional)<input maxLength={12} placeholder="EMP-012" value={f.manager_code} onChange={(e) => set("manager_code", e.target.value.trim())} /></label>
          </div>
          <div className="ui-row">
            <label>Work location<input required maxLength={30} value={f.work_location} onChange={(e) => set("work_location", e.target.value)} /></label>
            <label>Joining date<input required type="date" value={f.join_date} onChange={(e) => set("join_date", e.target.value)} /></label>
            <label>Employment type<select value={f.employment_type} onChange={(e) => set("employment_type", e.target.value)}><option value="permanent">Permanent</option><option value="contract">Contract</option></select></label>
            {f.employment_type === "contract" && <label>Contract ends<input required type="date" value={f.contract_end} onChange={(e) => set("contract_end", e.target.value)} /></label>}
          </div>
        </fieldset>
        <fieldset className="ui-fieldset">
          <legend>Identity and bank (optional)</legend>
          <p className="ui-help">Stored encrypted and shown afterwards only masked, to the people allowed to see them.</p>
          <div className="ui-row">
            <label>National ID<input maxLength={40} autoComplete="off" value={f.nid_number} onChange={(e) => set("nid_number", e.target.value)} /></label>
            <label>Tax ID (TIN)<input maxLength={40} autoComplete="off" value={f.tin_number} onChange={(e) => set("tin_number", e.target.value)} /></label>
            <label>Bank account<input maxLength={40} autoComplete="off" value={f.bank_account} onChange={(e) => set("bank_account", e.target.value)} /></label>
          </div>
        </fieldset>
        {create.isError && <p className="error" role="alert">{errorText(create.error)}</p>}
        <div className="buttons">
          <button className="primary" disabled={create.isPending}>Add the employee</button>
          <Link className="button" to="/people">Cancel</Link>
        </div>
      </form>
    </div>
  );
}
