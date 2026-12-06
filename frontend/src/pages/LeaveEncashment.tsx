import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { approverText, errorText } from "../format";

const money = (n: number) => n.toLocaleString("en-BD");

/** Yearly leave encashment (when the pay policy offers it): work out a closed leave year and send it, as one adjustment the HR manager
 *  approves, to be paid in this draft month. Balances do not change: only days above the carry-forward are paid. */
export default function LeaveEncashment({ year, month }: { year: number; month: number }) {
  const qc = useQueryClient();
  const [leaveYear, setLeaveYear] = useState(year - 1);
  const [shown, setShown] = useState<number | null>(null);
  const calc = useQuery({ queryKey: ["payroll", "encashment", shown], queryFn: () => api.leaveEncashment(shown!), enabled: shown !== null });
  const send = useMutation({
    mutationFn: () => api.sendLeaveEncashment({ year: shown!, pay_year: year, pay_month: month }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["payroll"] }),
  });
  const c = calc.data;
  return (
    <section>
      <h4>Leave encashment</h4>
      <form className="form" onSubmit={(e) => { e.preventDefault(); send.reset(); setShown(leaveYear); }}>
        <label>Leave year<input type="number" min={2000} max={year} value={leaveYear} onChange={(e) => setLeaveYear(Number(e.target.value))} /></label>
        <div className="buttons"><button>Work it out</button></div>
      </form>
      {calc.isFetching ? <p className="muted">Working it out…</p> : calc.isError ? <p className="error">{errorText(calc.error)}</p> : c && (
        <>
          <p>{c.year}, {c.leave_type} leave: {c.people} people, {money(c.total)} BDT. Up to {c.carry_forward_max} days carry forward; at most {c.max_days} days are paid.</p>
          {c.lines.length > 0 && (
            <div className="table-wrap"><table className="grid"><thead><tr><th>Employee</th><th className="num">Days</th><th className="num">Amount</th><th>How</th></tr></thead>
              <tbody>{c.lines.map((x) => <tr key={x.employee_code}><td>{x.employee_code} <span className="muted">{x.employee_name}</span></td><td className="num">{x.days}</td><td className="num">{money(x.amount)}</td><td className="muted">{x.detail}</td></tr>)}</tbody></table></div>
          )}
          {c.separate.length > 0 && <p className="muted">Not in this request (HR managers, or you): {c.separate.map((x) => `${x.employee_code} (${x.days} days)`).join(", ")}. Another payroll officer sends these from Adjustments (kind Leave encashment, note "{c.year ? `Leave encashment ${c.year}` : ""}"); an HR manager's goes to their reporting manager for approval.</p>}
          <p className="muted">{c.note}</p>
          {c.already_sent > 0 && !send.isSuccess && <p className="muted">{c.already_sent} people were already sent for {c.year}; they are not listed again.</p>}
          {c.lines.length > 0 && !send.isSuccess && (
            <div className="buttons"><button className="primary" disabled={send.isPending || send.isSuccess} onClick={() => send.mutate()}>
              Send for {year}-{String(month).padStart(2, "0")} to the HR manager</button></div>
          )}
          {send.isError && <p className="error">{errorText(send.error)}</p>}
          {send.isSuccess && <p role="status">Sent: {send.data.people} people, {money(send.data.total)} BDT, to {approverText(send.data.approver ?? "HR manager")}. Recalculate the draft once approved.</p>}
        </>
      )}
    </section>
  );
}
