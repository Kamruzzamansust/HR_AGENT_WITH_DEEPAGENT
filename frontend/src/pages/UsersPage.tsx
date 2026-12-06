import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { LoginRow, Me } from "../types";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";

const ROLES = ["employee", "manager", "hr_executive", "hr_manager", "payroll_officer", "sysadmin"];
const PRIVILEGED = ["hr_executive", "hr_manager", "payroll_officer", "sysadmin"];

/** Logins: switch one off or on, change its role, or create one for a new employee. Raising someone to a privileged role goes to the HR manager. */
export default function UsersPage({ user }: { user: Me }) {
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const list = useQuery({ queryKey: ["logins", search, page], queryFn: () => api.logins(search, page) });
  const pages = list.data ? Math.max(1, Math.ceil(list.data.total / list.data.page_size)) : 1;
  const [creating, setCreating] = useState(false);
  const [done, setDone] = useState("");
  return (
    <div className="page">
      <PageHeader title="Logins and roles" description={<>Lowering a role or switching a login off takes effect at once. Raising someone to {PRIVILEGED.map(humanize).join(", ")} waits for the HR manager's approval.</>}
        actions={<button className="primary" onClick={() => { setDone(""); setCreating(true); }}>Create a login</button>} />
      {done && <p className="ui-callout info" role="status">{done}</p>}
      <form className="ui-toolbar" role="search" onSubmit={(e) => { e.preventDefault(); setPage(1); setSearch(q.trim()); }}>
        <label>Find by code, name or email<input value={q} onChange={(e) => setQ(e.target.value)} /></label>
        <button>Search</button>
      </form>
      {list.isPending ? <Loading /> : list.isError ? <p className="error" role="alert">{errorText(list.error)}</p> : list.data.items.length === 0
        ? <EmptyState title={search ? "No logins match the search" : "No logins yet"} action={<button onClick={() => setCreating(true)}>Create a login</button>} /> : (
        <>
          <div className="table-wrap"><table className="grid">
            <thead><tr><th>Person</th><th>Email</th><th>Employee status</th><th>Role</th><th>Login</th><th><span className="sr-only">Actions</span></th></tr></thead>
            <tbody>{list.data.items.map((r) => <Row key={r.user_id} r={r} self={r.employee_code === user.employee_code} />)}</tbody>
          </table></div>
          <div className="buttons">
            <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</button>
            <span className="muted ui-num">Page {page} of {pages}</span>
            <button disabled={page >= pages} onClick={() => setPage((p) => p + 1)}>Next</button>
          </div>
        </>
      )}
      <Drawer open={creating} title="Create a login" onClose={() => setCreating(false)}>
        <NewLogin onCreated={(m) => { setCreating(false); setDone(m); }} />
      </Drawer>
    </div>
  );
}

const CURRENT = ["active", "probation", "onboarding"];

/** One login. A privileged role or switching a login off asks for a reason in the row (both are recorded). */
function Row({ r, self }: { r: LoginRow; self: boolean }) {
  const qc = useQueryClient();
  const [ask, setAsk] = useState<{ role?: string; is_active?: boolean } | null>(null);
  const [reason, setReason] = useState("");
  const change = useMutation({
    mutationFn: (b: { role?: string; is_active?: boolean; reason?: string }) => api.changeLogin(r.user_id, b),
    onSuccess: () => { setAsk(null); setReason(""); ["logins", "approvals"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); },
  });
  const pickRole = (role: string) => { change.reset(); if (PRIVILEGED.includes(role)) setAsk({ role }); else change.mutate({ role }); };
  const needReason = ask?.role !== undefined || ask?.is_active === false;
  return (
    <tr className={r.is_active ? "" : "muted"}>
      <td>{r.full_name} <span className="muted">{r.employee_code}</span></td><td>{r.email}</td><td><Status value={r.employee_status} /></td>
      <td>{self ? humanize(r.role) : (
        <select value={ask?.role ?? r.role} disabled={change.isPending || r.role_change_pending || !!ask} onChange={(e) => pickRole(e.target.value)}>
          {ROLES.map((x) => <option key={x} value={x}>{humanize(x)}</option>)}</select>
      )}{r.role_change_pending && <> <StatusBadge tone="warn">Change waiting for approval</StatusBadge></>}
        {change.data?.approval_id && <span role="status"> <StatusBadge tone="warn">Sent to the HR manager <span className="ui-num">#{change.data.approval_id}</span></StatusBadge></span>}
        {ask && (
          <form className="inline-form" onSubmit={(e) => { e.preventDefault(); change.mutate({ ...ask, reason: reason.trim() }); }}>
            <label>{ask.role ? `Why ${humanize(ask.role)}? (the HR manager reads this)` : ask.is_active === false ? "Why switch it off? (recorded)" : "Reason (optional)"}
              <input autoFocus required={needReason} minLength={needReason ? 3 : 0} maxLength={120} value={reason} onChange={(e) => setReason(e.target.value)} /></label>
            <button className="primary" disabled={change.isPending}>{ask.role ? "Send for approval" : ask.is_active === false ? "Switch off now" : "Switch on"}</button>
            <button type="button" onClick={() => { setAsk(null); setReason(""); }}>Cancel</button>
          </form>
        )}
        {change.isError && <span className="error" role="alert"> {errorText(change.error)}</span>}</td>
      <td>{r.is_active ? <StatusBadge tone="good">On</StatusBadge> : <StatusBadge>Off</StatusBadge>}</td>
      <td className="actions">{self ? <span className="muted">Your own</span>
        : !CURRENT.includes(r.employee_status) ? <span className="muted">Left the company</span>
        : <button disabled={change.isPending || !!ask} onClick={() => { change.reset(); setAsk({ is_active: !r.is_active }); }}>{r.is_active ? "Switch off" : "Switch on"}</button>}</td>
    </tr>
  );
}

function NewLogin({ onCreated }: { onCreated: (msg: string) => void }) {
  const qc = useQueryClient();
  const [f, setF] = useState({ employee_code: "", email: "", role: "employee", reason: "" });
  const go = useMutation({
    mutationFn: () => api.createLogin({ ...f, employee_code: f.employee_code.trim().toUpperCase(), email: f.email.trim() }),
    onSuccess: (r) => {
      onCreated(`Login created for ${f.employee_code.trim().toUpperCase()}${r.approval_id ? `; the role is waiting for the HR manager (#${r.approval_id})` : ""}.`);
      setF({ employee_code: "", email: "", role: "employee", reason: "" }); ["logins", "approvals"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
    },
  });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
        <label>Employee code<input required pattern="EMP-[0-9]{1,6}" placeholder="EMP-180" value={f.employee_code} onChange={(e) => setF({ ...f, employee_code: e.target.value })} /></label>
        <label>Work email<input required type="email" maxLength={120} value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></label>
        <label>Role<select value={f.role} onChange={(e) => setF({ ...f, role: e.target.value })}>{ROLES.map((x) => <option key={x} value={x}>{humanize(x)}</option>)}</select></label>
        {PRIVILEGED.includes(f.role) && <label className="wide">Why this role (the HR manager reads it)<input required minLength={3} maxLength={120} value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} /></label>}
        <p className="muted wide">The email must be the one the company sign-in uses. {PRIVILEGED.includes(f.role) ? "The login starts as Employee until the HR manager approves the role." : ""}</p>
        <div className="buttons"><button className="primary" disabled={go.isPending}>Create the login</button></div>
        {go.isError && <p className="error wide" role="alert">{errorText(go.error)}</p>}
    </form>
  );
}
