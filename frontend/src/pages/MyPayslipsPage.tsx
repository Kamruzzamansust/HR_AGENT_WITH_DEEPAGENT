import { useMutation, useQuery } from "@tanstack/react-query";
import * as api from "../api";
import { errorText } from "../format";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatCard from "../components/ui/StatCard";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

export default function MyPayslipsPage() {
  const q = useQuery({ queryKey: ["payslips"], queryFn: api.myPayslips });
  const pf = useQuery({ queryKey: ["payslips", "pf"], queryFn: api.myProvidentFund });
  const tax = useQuery({ queryKey: ["payslips", "tax"], queryFn: api.myTax });
  const bdt = (n?: number) => (n ?? 0).toLocaleString("en-BD");
  const open = useMutation({ mutationFn: (s: { year: number; month: number }) => api.openProtected(api.payslipPdfPath(s.year, s.month)) });
  const cert = useMutation({ mutationFn: (year: string) => api.openProtected(api.myTaxCertificatePath(year)) });
  // the provident fund tab only for those it applies to (as before: offered, or contributions already made)
  const hasPf = pf.isPending || (!!pf.data && (pf.data.offered || pf.data.own > 0));
  const tabs: Tab[] = [
    { id: "slips", label: "Payslips" },
    ...(hasPf ? [{ id: "pf", label: "Provident fund" }] : []),
    ...(tax.isError ? [] : [{ id: "tax", label: "Salary tax" }]),
  ];
  const [tab, setTab] = useTab(tabs.map((t) => t.id));
  const t = tax.data;
  return (
    <div className="page">
      <PageHeader title="My payslips" description={<>A slip appears once that month's payroll has been handed to Finance.</>} />
      <Tabs tabs={tabs} active={tab} onChange={setTab} label="Pay sections">
        {tab === "slips" && (q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p> : q.data.length === 0 ? <EmptyState title="No payslips yet">Your first slip appears after your first payroll month is handed to Finance.</EmptyState> : (
          <>
            {open.isError && <p className="error" role="alert">{errorText(open.error)}</p>}
            <div className="table-wrap"><table className="grid"><thead><tr><th>Month</th><th className="num">Net pay (BDT)</th><th><span className="sr-only">Actions</span></th></tr></thead>
              <tbody>{q.data.map((s) => (
                <tr key={s.period}><td>{s.month_name}</td><td className="num">{s.net_pay.toLocaleString("en-BD")}</td>
                  <td className="actions"><button disabled={open.isPending} onClick={() => open.mutate(s)} aria-label={`Open the ${s.month_name} payslip as PDF`}>Open PDF</button></td></tr>
              ))}</tbody></table></div>
          </>
        ))}
        {tab === "pf" && (pf.isPending ? <Loading /> : pf.data && (
          <section>
            <h3>Provident fund</h3>
            <div className="ui-stats">
              <StatCard label="Your contributions (BDT)" value={<span className="ui-num">{bdt(pf.data.own)}</span>} />
              <StatCard label="The company's (BDT)" value={<span className="ui-num">{bdt(pf.data.company)}</span>} />
              <StatCard label="Months" value={<span className="ui-num">{pf.data.months}</span>} />
            </div>
            <p className="ui-help">{pf.data.note}</p>
          </section>
        ))}
        {tab === "tax" && (tax.isPending ? <Loading /> : t && (
          <section>
            <div className="row-head"><h3>Salary tax {t.tax_year}</h3>
              <button disabled={cert.isPending} onClick={() => cert.mutate(t.tax_year)}>Open the tax deduction certificate</button></div>
            {cert.isError && <p className="error" role="alert">{errorText(cert.error)}</p>}
            {t.available && <>
              <div className="ui-stats">
                <StatCard label="Tax for the year (BDT)" value={<span className="ui-num">{bdt(t.tax)}</span>} />
                <StatCard label="Deducted so far (BDT)" value={<span className="ui-num">{bdt(t.deducted_so_far)}</span>} hint={<span className="ui-num">Over {t.months_paid} month(s)</span>} />
              </div>
              <dl className="facts">
                <div><dt>Projected income (BDT)</dt><dd className="ui-num">{bdt(t.income)}</dd></div>
                <div><dt>Exempt (BDT)</dt><dd className="ui-num">{bdt(t.exempt)}</dd></div>
                <div><dt>Taxable (BDT)</dt><dd className="ui-num">{bdt(t.taxable)}</dd></div>
                <div><dt>Tax-free up to (BDT)</dt><dd className="ui-num">{bdt(t.threshold)}</dd></div>
                {!!t.rebate && <div><dt>Investment rebate (BDT)</dt><dd className="ui-num">{bdt(t.rebate)}</dd></div>}
              </dl>
            </>}
            <p className="ui-help">{t.note} To declare an investment, or if your category is wrong, contact payroll.</p>
          </section>
        ))}
      </Tabs>
    </div>
  );
}
