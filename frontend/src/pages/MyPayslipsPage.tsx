import { useMutation, useQuery } from "@tanstack/react-query";
import * as api from "../api";
import { errorText } from "../format";

export default function MyPayslipsPage() {
  const q = useQuery({ queryKey: ["payslips"], queryFn: api.myPayslips });
  const pf = useQuery({ queryKey: ["payslips", "pf"], queryFn: api.myProvidentFund });
  const tax = useQuery({ queryKey: ["payslips", "tax"], queryFn: api.myTax });
  const bdt = (n?: number) => (n ?? 0).toLocaleString("en-BD");
  const open = useMutation({ mutationFn: (s: { year: number; month: number }) => api.openProtected(api.payslipPdfPath(s.year, s.month)) });
  const cert = useMutation({ mutationFn: (year: string) => api.openProtected(api.myTaxCertificatePath(year)) });
  return (
    <div className="page">
      <h2>My payslips</h2>
      <p className="muted">A slip appears once that month's payroll has been handed to Finance.</p>
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <p className="muted">No payslips yet.</p> : (
        <table className="grid"><thead><tr><th>Month</th><th>Net pay (BDT)</th><th></th></tr></thead>
          <tbody>{q.data.map((s) => (
            <tr key={s.period}><td>{s.month_name}</td><td>{s.net_pay.toLocaleString("en-BD")}</td>
              <td><button disabled={open.isPending} onClick={() => open.mutate(s)}>Open PDF</button></td></tr>
          ))}</tbody></table>
      )}
      {open.isError && <p className="error">{errorText(open.error)}</p>}
      {pf.data && (pf.data.offered || pf.data.own > 0) && (
        <section>
          <h3>Provident fund</h3>
          <p>Your contributions: {pf.data.own.toLocaleString("en-BD")} BDT · the company's: {pf.data.company.toLocaleString("en-BD")} BDT · over {pf.data.months} month(s).</p>
          <p className="muted">{pf.data.note}</p>
        </section>
      )}
      {tax.data && (
        <section>
          <h3>Salary tax {tax.data.tax_year}</h3>
          {tax.data.available ? <>
            <p>Projected income {bdt(tax.data.income)} BDT · exempt {bdt(tax.data.exempt)} · taxable {bdt(tax.data.taxable)} · tax-free up to {bdt(tax.data.threshold)}
              {tax.data.rebate ? ` · investment rebate ${bdt(tax.data.rebate)}` : ""}.</p>
            <p>Tax for the year: <strong>{bdt(tax.data.tax)} BDT</strong> · deducted so far: {bdt(tax.data.deducted_so_far)} BDT over {tax.data.months_paid} month(s).</p>
          </> : null}
          <p className="muted">{tax.data.note} To declare an investment, or if your category is wrong, contact payroll.</p>
          <div className="buttons"><button disabled={cert.isPending} onClick={() => cert.mutate(tax.data.tax_year)}>Tax deduction certificate {tax.data.tax_year}</button></div>
          {cert.isError && <p className="error">{errorText(cert.error)}</p>}
        </section>
      )}
    </div>
  );
}
