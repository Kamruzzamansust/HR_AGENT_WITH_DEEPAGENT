import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { approverText, errorText, humanize } from "../format";

const KINDS = ["festival_bonus", "performance_bonus", "profit_bonus"];
const money = (n: number) => n.toLocaleString("en-BD");

/** Works out a bonus for everyone eligible under the pay policy (read-only), then sends the list as one adjustment request. */
export default function BonusCalculator({ year, month }: { year: number; month: number }) {
  const qc = useQueryClient();
  const [f, setF] = useState({ kind: "festival_bonus", pool: "", note: "" });
  const calc = useMutation({ mutationFn: () => api.calculateBonus({ year, month, kind: f.kind, pool: f.pool ? Number(f.pool) : undefined }) });
  const send = useMutation({
    mutationFn: () => api.proposeAdjustment({ year, month, kind: f.kind, note: f.note.trim(), lines: calc.data!.lines.map((l) => ({ employee_code: l.employee_code, amount: l.amount })) }),
    onSuccess: () => { calc.reset(); qc.invalidateQueries({ queryKey: ["payroll"] }); },
  });
  const change = (v: Partial<typeof f>) => { calc.reset(); send.reset(); setF({ ...f, ...v }); };
  return (
    <section>
      <h4>Bonus calculator</h4>
      <form className="form" onSubmit={(e) => { e.preventDefault(); calc.mutate(); }}>
        <label>Bonus<select value={f.kind} onChange={(e) => change({ kind: e.target.value })}>{KINDS.map((k) => <option key={k} value={k}>{humanize(k)}</option>)}</select></label>
        {f.kind === "profit_bonus" && <label>Pool to share equally (BDT, only if the policy shares a pool)<input type="number" min={1} value={f.pool} onChange={(e) => change({ pool: e.target.value })} /></label>}
        <div className="buttons"><button disabled={calc.isPending}>Work it out</button></div>
        {calc.isError && <p className="error wide">{errorText(calc.error)}</p>}
      </form>
      {calc.data && (
        <div className="card">
          <p>{calc.data.people} people · {money(calc.data.total)} BDT</p>
          {calc.data.lines.length > 0 && (
            <div className="table-wrap"><table className="grid"><thead><tr><th>Employee</th><th className="num">Amount (BDT)</th><th>How</th></tr></thead>
              <tbody>{calc.data.lines.map((l) => <tr key={l.employee_code}><td>{l.employee_code} <span className="muted">{l.employee_name}</span></td><td className="num">{money(l.amount)}</td><td className="muted">{l.detail}</td></tr>)}</tbody></table></div>
          )}
          {calc.data.separate.length > 0 && <p>Send on their own: {calc.data.separate.map((l) => `${l.employee_code} ${money(l.amount)}`).join(", ")}</p>}
          <p className="muted">{calc.data.note}</p>
          {calc.data.lines.length > 0 && (
            <form className="form" onSubmit={(e) => { e.preventDefault(); send.mutate(); }}>
              <label className="wide">Reason<input required minLength={3} maxLength={200} placeholder="Eid-ul-Fitr 2026" value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} /></label>
              <div className="buttons"><button className="primary" disabled={send.isPending}>Send as an adjustment</button></div>
              {send.isError && <p className="error wide">{errorText(send.error)}</p>}
            </form>
          )}
        </div>
      )}
      {send.isSuccess && <p role="status">{send.data.status === "approved" ? "Recorded within the approval limit. Recalculate the draft."
        : `Sent to ${approverText(send.data.approver ?? "HR manager")}. Recalculate the draft once approved.`}</p>}
    </section>
  );
}
