import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize, isoDay } from "../format";
import type { Me } from "../types";
import BonusCalculator from "./BonusCalculator";
import LeaveEncashment from "./LeaveEncashment";
import PayAdjustments from "./PayAdjustments";
import PaymentDetailsSection from "./PaymentDetailsSection";
import PaymentFiles, { JournalAndCheck } from "./PaymentFiles";
import PayPolicy from "./PayPolicy";
import PfReturns from "./PfReturns";
import Settlements from "./Settlements";
import StatutoryReports, { Wppf } from "./StatutoryReports";
import TaxSettings from "./TaxSettings";

const money = (n: number) => n.toLocaleString("en-BD");

/** The run console. Steps go draft -> validated -> (HR manager approves) -> approved -> handed to Finance. The server enforces the order. */
export default function PayrollPage({ user }: { user: Me }) {
  const officer = user.permissions.includes("payroll.prepare");
  const runs = useQuery({ queryKey: ["payroll", "runs"], queryFn: api.payrollRuns });
  const pol = useQuery({ queryKey: ["pay-policy"], queryFn: api.payPolicy });
  const [period, setPeriod] = useState(isoDay(new Date()).slice(0, 7));
  const [year, month] = period.split("-").map(Number);

  return (
    <div className="page">
      <h2>Payroll</h2>
      <section>
        <h3>Runs</h3>
        {runs.isPending ? <p className="muted">Loading…</p> : runs.isError ? <p className="error">{errorText(runs.error)}</p> : (
          <table className="grid"><thead><tr><th>Month</th><th>Status</th><th>People</th><th>Gross</th><th>Net</th><th>Rules</th></tr></thead>
            <tbody>{runs.data.map((r) => (
              <tr key={r.id}><td>{officer ? <button className="link" onClick={() => setPeriod(r.period)}>{r.period}</button> : r.period}</td><td>{humanize(r.status)}</td>
                <td>{r.employees}</td><td>{money(r.total_gross)}</td><td>{money(r.total_net)}</td><td className="muted">{r.rules_version}</td></tr>
            ))}</tbody></table>
        )}
      </section>
      {officer && (
        <>
          <label className="inline">Month<input type="month" value={period} onChange={(e) => e.target.value && setPeriod(e.target.value)} /></label>
          <Month key={period} year={year} month={month} status={runs.data?.find((r) => r.period === period)?.status} encash={!!pol.data?.policy.leave_encashment?.enabled} />
          {pol.data?.policy.gratuity.enabled && <GratuityProvision year={year} month={month} />}
          <Settlements />
          {user.permissions.includes("payment.details") && <PaymentLookup self={user.employee_code} />}
          <StatutoryReports />
          {pol.data?.policy.wppf?.enabled && <Wppf />}
        </>
      )}
      <PayPolicy canEdit={user.permissions.includes("payroll.policy")} />
      {user.permissions.includes("payroll.tax") && <TaxSettings />}
      {user.permissions.includes("payroll.fund") && <PfReturns />}
      {!officer && <p className="muted">Run steps are done by the payroll officer. You approve runs from the Approvals page.</p>}
    </div>
  );
}

function Month({ year, month, status, encash }: { year: number; month: number; status?: string; encash: boolean }) {
  const qc = useQueryClient();
  const preview = useQuery({ queryKey: ["payroll", "preview", year, month], queryFn: () => api.payrollPreview(year, month) });
  const diffs = useQuery({ queryKey: ["payroll", "diffs", year, month], queryFn: () => api.payrollDiscrepancies(year, month), enabled: !!status });
  const step = useMutation({
    mutationFn: (s: string) => api.payrollStep(s, year, month),
    onSuccess: () => ["payroll", "approvals", "dashboard"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })),
  });
  const exp = useMutation({ onMutate: () => step.reset(), mutationFn: () => api.downloadProtected(api.payrollExportPath(year, month), `payroll-${year}-${String(month).padStart(2, "0")}.csv`) });
  const actions: [string, string][] = !status || status === "draft" ? [["prepare", status ? "Recalculate draft" : "Prepare draft"], ...(status ? [["validate", "Validate"]] as [string, string][] : [])]
    : status === "validated" ? [["submit", "Send to the HR manager"], ["reopen", "Reopen"]]
    : status === "approved" ? [["hand-off", "Hand to Finance"]] : [];
  const p = preview.data;

  return (
    <section>
      <h3>{year}-{String(month).padStart(2, "0")} {status && <span className="muted">· {humanize(status)}</span>}</h3>
      {preview.isPending ? <p className="muted">Calculating…</p> : preview.isError ? <p className="error">{errorText(preview.error)}</p> : p && (
        <>
          <ul className="cards">
            <li className="card"><span className="card-value">{p.employees}</span><span>People in the calculation</span></li>
            <li className="card"><span className="card-value">{money(p.total_gross)}</span><span>Gross</span></li>
            <li className="card"><span className="card-value">{money(p.total_net)}</span><span>Net</span></li>
          </ul>
          {p.stored_run && <p>Stored run: {p.stored_run.records} records, {p.stored_run.matches} match the calculation, {p.stored_run.employees_with_differences} differ.</p>}
          {p.left_out.length > 0 && <p className="muted">Paid by hand (joined or left mid-month): {p.left_out.map((x) => x.employee_code + (x.benefit_lines?.length
            ? ` (benefit plans: ${x.benefit_lines.map((b) => `${b.kind === "benefit_allowance" ? "+" : "−"}${money(b.amount)}`).join(", ")})` : "")).join(", ")}</p>}
        </>
      )}
      {diffs.data && diffs.data.count > 0 && (
        <>
          <p className="error">{diffs.data.count} difference(s) between the stored run and the rules. Validation is refused until they are fixed.</p>
          <table className="grid"><thead><tr><th>Employee</th><th>Problem</th><th>Difference</th><th>Detail</th></tr></thead>
            <tbody>{diffs.data.discrepancies.map((d, i) => (
              <tr key={i}><td>{d.employee_code}</td><td>{humanize(d.kind)}</td><td>{money(d.difference)}</td><td>{d.detail}</td></tr>
            ))}</tbody></table>
          <p className="muted">{diffs.data.note}</p>
        </>
      )}
      <div className="buttons">
        {actions.map(([s, label]) => <button key={s} className={s === "prepare" ? "" : "primary"} disabled={step.isPending || (s === "validate" && (diffs.data?.count ?? 0) > 0)} onClick={() => { exp.reset(); step.mutate(s); }}>{label}</button>)}
        {(status === "approved" || status === "handed_to_finance") && <button disabled={exp.isPending} onClick={() => exp.mutate()}>Export CSV</button>}
      </div>
      {(step.error ?? exp.error) && <p className="error">{errorText(step.error ?? exp.error)}</p>}
      {step.isSuccess && <p role="status">Done.</p>}
      {(status === "approved" || status === "handed_to_finance") && <JournalAndCheck year={year} month={month} />}
      {status === "handed_to_finance" && <PaymentFiles year={year} month={month} />}
      <PayAdjustments year={year} month={month} open={!status || status === "draft"} />
      {(!status || status === "draft") && <BonusCalculator year={year} month={month} />}
      {(!status || status === "draft") && encash && <LeaveEncashment year={year} month={month} />}
    </section>
  );
}

/** Payment details by employee code, for payroll (who cannot open person pages). Same rules as on the person page. */
function PaymentLookup({ self }: { self?: string | null }) {
  const [input, setInput] = useState("");
  const [code, setCode] = useState("");
  return (
    <section>
      <h3>Payment details lookup</h3>
      <form className="form" onSubmit={(e) => { e.preventDefault(); setCode(input.trim().toUpperCase()); }}>
        <label>Employee code<input required pattern="[Ee][Mm][Pp]-[0-9]{1,6}" value={input} onChange={(e) => setInput(e.target.value)} /></label>
        <div className="buttons"><button>Look up</button></div>
      </form>
      {code && <PaymentDetailsSection key={code} code={code} self={code === self} />}
    </section>
  );
}

/** Read-only: what everyone employed at the month end would be owed in gratuity, against the month before. The journal posts the movement. */
function GratuityProvision({ year, month }: { year: number; month: number }) {
  const q = useQuery({ queryKey: ["payroll", "gratuity", year, month], queryFn: () => api.gratuityProvision(year, month) });
  const p = q.data;
  return (
    <section>
      <h3>Gratuity provision {p && <span className="muted">· as of {p.as_of}</span>}</h3>
      {q.isPending ? <p className="muted">Calculating…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : p && (
        <>
          <ul className="cards">
            <li className="card"><span className="card-value">{money(p.liability)}</span><span>Liability at the month end</span></li>
            <li className="card"><span className="card-value">{money(p.previous)}</span><span>Previous month end</span></li>
            <li className="card"><span className="card-value">{money(p.movement)}</span><span>Movement</span></li>
          </ul>
          {p.people.length > 0 && (
            <table className="grid"><thead><tr><th>Employee</th><th>Years</th><th>Base</th><th>Provision</th><th>Previous</th><th>Change</th></tr></thead>
              <tbody>{p.people.map((x) => (
                <tr key={x.employee_code}><td>{x.employee_code} <span className="muted">{x.employee_name}</span></td><td>{x.years}</td><td>{money(x.base)}</td>
                  <td>{money(x.amount)}</td><td>{money(x.previous)}</td><td>{money(x.change)}</td></tr>))}</tbody></table>
          )}
          <p className="muted">{p.note}</p>
        </>
      )}
    </section>
  );
}
