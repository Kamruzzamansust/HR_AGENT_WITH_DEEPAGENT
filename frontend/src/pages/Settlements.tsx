import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { approverText, errorText, humanize } from "../format";
import type { Separation, SettlementLine } from "../types";
import { SEPARATIONS } from "./PayPolicy";
import { Status } from "../components/ui/StatusBadge";

const money = (n: number) => n.toLocaleString("en-BD");

/** Final settlement: work it out from the pay policy, send it to the HR manager, and see past ones. Finance pays. */
export default function Settlements() {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["payroll", "settlements"], queryFn: api.settlements });
  const [f, setF] = useState<{ code: string; type: Separation | ""; lwd: string }>({ code: "", type: "", lwd: "" });
  const est = useMutation({ mutationFn: () => api.settlementEstimate(f.code.trim().toUpperCase(), f.type || undefined, f.lwd || undefined) });
  const send = useMutation({
    mutationFn: () => api.proposeSettlement(f.code.trim().toUpperCase(), f.type || undefined, f.lwd || undefined),
    onSuccess: () => { est.reset(); qc.invalidateQueries({ queryKey: ["payroll", "settlements"] }); },
  });
  const change = (v: Partial<typeof f>) => { est.reset(); send.reset(); setF({ ...f, ...v }); };
  return (
    <section>
      <h3>Final settlements</h3>
      <form className="form" onSubmit={(e) => { e.preventDefault(); est.mutate(); }}>
        <label>Employee code<input required pattern="EMP-[0-9]{1,6}" placeholder="EMP-057" value={f.code} onChange={(e) => change({ code: e.target.value })} /></label>
        <label>How they leave<select value={f.type} onChange={(e) => change({ type: e.target.value as Separation | "" })}>
          <option value="">From the record (approved termination, else resignation)</option>{SEPARATIONS.map((s) => <option key={s} value={s}>{humanize(s)}</option>)}</select></label>
        <label>Last working day (default: recorded exit date)<input type="date" value={f.lwd} onChange={(e) => change({ lwd: e.target.value })} /></label>
        <div className="buttons"><button disabled={est.isPending}>Work it out</button></div>
        {est.isError && <p className="error wide">{errorText(est.error)}</p>}
      </form>
      {est.data && (
        <div className="card">
          <p>{est.data.employee_code} · {humanize(est.data.separation_type)} · last day {est.data.last_working_day} · {est.data.completed_years} completed year(s) · policy version {est.data.policy_version}</p>
          <Lines lines={est.data.lines} total={est.data.total} />
          <p className="muted">{est.data.note}</p>
          <button className="primary" disabled={send.isPending} onClick={() => send.mutate()}>Send to the HR manager</button>
          {send.isError && <span className="error"> {errorText(send.error)}</span>}
        </div>
      )}
      {send.isSuccess && <p role="status">Sent to {approverText(send.data.approver)} (#{send.data.approval_id}).</p>}
      {list.isError && <p className="error">{errorText(list.error)}</p>}
      {list.data && list.data.length > 0 && (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Employee</th><th>Type</th><th>Last day</th><th className="num">Total (BDT)</th><th>Status</th><th></th></tr></thead>
          <tbody>{list.data.map((r) => (
            <tr key={r.id}><td>{r.employee_code} <span className="muted">{r.employee_name}</span></td><td>{humanize(r.separation_type)}</td><td>{r.last_working_day}</td>
              <td className="num">{money(r.total)}</td><td><Status value={r.status} /></td>
              <td><details><summary>Lines</summary><Lines lines={r.lines} total={r.total} /></details></td></tr>
          ))}</tbody></table></div>
      )}
    </section>
  );
}

function Lines({ lines, total }: { lines: SettlementLine[]; total: number }) {
  return (
    <div className="table-wrap"><table className="grid"><tbody>
      {lines.map((l, i) => <tr key={i}><td>{humanize(l.item)}</td><td className="muted">{l.detail}</td><td>{money(l.amount)}</td></tr>)}
      <tr><td><strong>Total</strong></td><td></td><td><strong>{money(total)}</strong></td></tr>
    </tbody></table></div>
  );
}
