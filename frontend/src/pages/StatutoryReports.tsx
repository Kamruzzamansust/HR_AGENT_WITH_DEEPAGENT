import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";

const money = (n: number) => n.toLocaleString("en-BD");
/** The income year (July to June) a date falls in, e.g. 2026-27. */
export const incomeYear = (d = new Date()) => { const y = d.getMonth() >= 6 ? d.getFullYear() : d.getFullYear() - 1; return `${y}-${String((y + 1) % 100).padStart(2, "0")}`; };
const YEAR = /^\d{4}-\d{2}$/;

/** Salary statement for the withholding returns (with TINs) and any employee's tax deduction certificate. Payroll only; every download is audited. */
export default function StatutoryReports() {
  const [year, setYear] = useState(incomeYear());
  const [month, setMonth] = useState("");
  const [code, setCode] = useState("");
  const statement = useMutation({ mutationFn: () => api.downloadProtected(api.taxStatementPath(year, Number(month) || undefined), `salary-statement-${year}.csv`) });
  const cert = useMutation({ mutationFn: () => api.openProtected(api.taxCertificatePath(year, code.trim().toUpperCase())) });
  return (
    <section>
      <h3>Tax returns</h3>
      <p className="muted">From runs handed to Finance. The statement holds every TIN in full: keep it within payroll and Finance.</p>
      <form className="form" onSubmit={(e) => { e.preventDefault(); statement.mutate(); }}>
        <label>Income year<input required pattern="\d{4}-\d{2}" value={year} onChange={(e) => setYear(e.target.value)} /></label>
        <label>Month (empty = the whole year)<select value={month} onChange={(e) => setMonth(e.target.value)}>
          <option value="">Whole year</option>{Array.from({ length: 12 }, (_, i) => <option key={i} value={i + 1}>{new Date(2000, i).toLocaleString("en", { month: "long" })}</option>)}</select></label>
        <div className="buttons"><button disabled={statement.isPending || !YEAR.test(year)}>Download salary statement</button></div>
      </form>
      <form className="form" onSubmit={(e) => { e.preventDefault(); cert.mutate(); }}>
        <label>Employee code<input required pattern="EMP-[0-9]{1,6}" value={code} onChange={(e) => setCode(e.target.value)} /></label>
        <div className="buttons"><button disabled={cert.isPending || !YEAR.test(year)}>Open tax certificate</button></div>
      </form>
      {(statement.error ?? cert.error) && <p className="error">{errorText(statement.error ?? cert.error)}</p>}
    </section>
  );
}

/** Workers' Profit Participation Fund: payroll enters the closed year's net profit, the HR manager approves, shares are recorded and people told.
 *  Finance pays; nothing is paid here. Only shown when the pay policy turns it on. */
export function Wppf() {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["payroll", "wppf"], queryFn: api.wppfYears });
  const [year, setYear] = useState("");
  const [profit, setProfit] = useState("");
  const [open, setOpen] = useState<number | null>(null);
  const shares = useQuery({ queryKey: ["payroll", "wppf", open], queryFn: () => api.wppfShares(open!), enabled: open !== null });
  const propose = useMutation({
    mutationFn: () => api.proposeWppf(year.trim(), Number(profit)),
    onSuccess: () => { setProfit(""); ["payroll", "approvals"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); },
  });
  return (
    <section>
      <h3>Workers' profit participation fund</h3>
      <p className="muted">Enter a year's audited net profit after the year closes. The HR manager approves; Finance pays the shares and deposits the funds.</p>
      <form className="form" onSubmit={(e) => { e.preventDefault(); propose.mutate(); }}>
        <label>Income year<input required pattern="\d{4}-\d{2}" placeholder="2025-26" value={year} onChange={(e) => setYear(e.target.value)} /></label>
        <label>Net profit (BDT)<input required type="number" min={1} value={profit} onChange={(e) => setProfit(e.target.value)} /></label>
        <div className="buttons"><button className="primary" disabled={propose.isPending}>Send for approval</button></div>
      </form>
      {propose.isError && <p className="error">{errorText(propose.error)}</p>}
      {propose.isSuccess && <p role="status">Sent: {propose.data.members} people, {money(propose.data.share)} BDT each.</p>}
      {list.isError ? <p className="error">{errorText(list.error)}</p> : list.data && list.data.length > 0 && (
        <table className="grid"><thead><tr><th>Year</th><th>Net profit</th><th>Fund</th><th>Cash to share</th><th>People</th><th>Each</th><th>Status</th><th></th></tr></thead>
          <tbody>{list.data.map((w) => (
            <tr key={w.id}><td>{w.fund_year}</td><td>{money(w.net_profit)}</td><td>{money(w.contribution)}</td><td>{money(w.cash)}</td><td>{w.members}</td><td>{money(w.share)}</td>
              <td>{humanize(w.status)}</td><td>{w.status === "approved" && <button className="link" onClick={() => setOpen(open === w.id ? null : w.id)}>{open === w.id ? "Hide" : "Shares"}</button>}</td></tr>
          ))}</tbody></table>
      )}
      {open !== null && shares.data && (
        <table className="grid"><thead><tr><th>Employee</th><th>Share (BDT)</th></tr></thead>
          <tbody>{shares.data.map((s) => <tr key={s.employee_code}><td>{s.employee_code} <span className="muted">{s.employee_name}</span></td><td>{money(s.amount)}</td></tr>)}</tbody></table>
      )}
    </section>
  );
}
