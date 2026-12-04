import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText } from "../format";
import type { Me } from "../types";

const money = (n: number | null | undefined) => (n == null ? "—" : n.toLocaleString("en-BD"));

/** Pay on the person page, for the payroll officer and the HR manager. A change is a proposal the HR manager approves. */
export default function SalarySection({ user, code }: { user: Me; code: string }) {
  const q = useQuery({ queryKey: ["salary", code], queryFn: () => api.salary(code) });
  if (q.isPending) return <section><h3>Salary</h3><p className="muted">Loading…</p></section>;
  if (q.isError) return <section><h3>Salary</h3><p className="error">{errorText(q.error)}</p></section>;
  const s = q.data;
  return (
    <section>
      <h3>Salary</h3>
      {s.current ? (
        <dl className="facts">
          <div><dt>Gross</dt><dd>{money(s.current.gross)}</dd></div><div><dt>Basic</dt><dd>{money(s.current.basic)}</dd></div>
          <div><dt>House rent</dt><dd>{money(s.current.house_rent)}</dd></div><div><dt>Medical</dt><dd>{money(s.current.medical)}</dd></div>
          <div><dt>Conveyance</dt><dd>{money(s.current.conveyance)}</dd></div><div><dt>Since</dt><dd>{s.current.effective_from}</dd></div>
          <div><dt>Pay band ({s.designation})</dt><dd>{money(s.pay_band.min)} – {money(s.pay_band.max)}</dd></div>
        </dl>
      ) : <p className="muted">No salary in force today.</p>}
      {s.scheduled.map((x) => <p key={x.effective_date} role="status">Scheduled from {x.effective_date}: gross {money(x.new_gross)}{x.reason ? ` (${x.reason})` : ""}</p>)}
      {s.history.length > 0 && (
        <table className="grid"><thead><tr><th>From</th><th>Old gross</th><th>New gross</th><th>Reason</th></tr></thead>
          <tbody>{s.history.map((h, i) => <tr key={i}><td>{h.effective_date}</td><td>{money(h.old_gross)}</td><td>{money(h.new_gross)}</td><td>{h.reason}</td></tr>)}</tbody></table>
      )}
      {user.permissions.includes("compensation.propose") && code !== user.employee_code && <Revise code={code} band={s.pay_band} />}
    </section>
  );
}

function Revise({ code, band }: { code: string; band: { min: number; max: number } }) {
  const qc = useQueryClient();
  const [f, setF] = useState({ new_gross: "", effective_date: "", reason: "" });
  const go = useMutation({
    mutationFn: () => api.proposeRevision(code, { new_gross: Number(f.new_gross), effective_date: f.effective_date, reason: f.reason.trim() }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["approvals"] }); setF({ new_gross: "", effective_date: "", reason: "" }); },
  });
  return (
    <form className="form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
      <label>New gross<input required type="number" min={band.min} max={band.max} value={f.new_gross} onChange={(e) => setF({ ...f, new_gross: e.target.value })} /></label>
      <label>From month (starts on the 1st)<input required type="month" value={f.effective_date.slice(0, 7)} onChange={(e) => setF({ ...f, effective_date: e.target.value ? `${e.target.value}-01` : "" })} /></label>
      <label>Reason<input required minLength={3} maxLength={80} placeholder="Annual increment" value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} /></label>
      <div className="buttons"><button className="primary" disabled={go.isPending}>Send to the HR manager</button></div>
      {go.isError && <p className="error wide">{errorText(go.error)}</p>}
      {go.isSuccess && <p className="wide" role="status">Request #{go.data.approval_id} is waiting for the HR manager. Pay changes only when it is approved.</p>}
    </form>
  );
}
