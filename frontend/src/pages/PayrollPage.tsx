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
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";
import EmptyState from "../components/ui/EmptyState";
import StatCard from "../components/ui/StatCard";
import Steps from "../components/ui/Steps";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

const money = (n: number) => n.toLocaleString("en-BD");

/** The run console. Steps go draft -> validated -> (HR manager approves) -> approved -> handed to Finance. The server enforces the order. */
const STEPS = ["Prepare the draft", "Validate", "HR manager approves", "Hand to Finance"];
const STEP_AT: Record<string, number> = { draft: 1, validated: 2, approved: 3, handed_to_finance: 4 };

/** The run console. Steps go draft -> validated -> (HR manager approves) -> approved -> handed to Finance. The server enforces the order. */
export default function PayrollPage({ user }: { user: Me }) {
  const can = (p: string) => user.permissions.includes(p);
  const officer = can("payroll.prepare");
  const runs = useQuery({ queryKey: ["payroll", "runs"], queryFn: api.payrollRuns });
  const pol = useQuery({ queryKey: ["pay-policy"], queryFn: api.payPolicy });
  const [period, setPeriod] = useState(isoDay(new Date()).slice(0, 7));
  const [year, month] = period.split("-").map(Number);
  const tabs: Tab[] = [
    ...(officer ? [{ id: "month", label: "Monthly run" }] : []),
    { id: "runs", label: "All runs" },
    ...(officer ? [{ id: "settlements", label: "Final settlements" }] : []),
    ...(officer && can("payment.details") ? [{ id: "payment", label: "Payment details" }] : []),
    ...(officer || can("payroll.fund") ? [{ id: "statutory", label: "Tax and funds" }] : []),
    { id: "settings", label: can("payroll.tax") ? "Pay policy and tax" : "Pay policy" },
  ];
  const [tab, setTab] = useTab(tabs.map((t) => t.id));
  const open = (p: string) => { setPeriod(p); setTab("month"); };

  return (
    <div className="page">
      <PageHeader title="Payroll"
        description={officer ? "Prepare, check and hand over each month's run. The HR manager approves runs on the Approvals page." : "Run steps are done by the payroll officer. You approve runs from the Approvals page."}
        actions={officer && tab === "month" && <label>Month<input type="month" value={period} onChange={(e) => e.target.value && setPeriod(e.target.value)} /></label>} />
      <Tabs tabs={tabs} active={tab} onChange={setTab} label="Payroll sections">
        {tab === "month" && (
          <>
            <Month key={period} year={year} month={month} status={runs.data?.find((r) => r.period === period)?.status} encash={!!pol.data?.policy.leave_encashment?.enabled} />
            {pol.data?.policy.gratuity.enabled && <GratuityProvision year={year} month={month} />}
          </>
        )}
        {tab === "runs" && (
          runs.isPending ? <Loading /> : runs.isError ? <p className="error" role="alert">{errorText(runs.error)}</p> : runs.data.length === 0 ? <EmptyState title="No runs yet" /> : (
            <div className="table-wrap"><table className="grid"><thead><tr><th>Month</th><th>Status</th><th className="num">People</th><th className="num">Gross (BDT)</th><th className="num">Net (BDT)</th><th>Rules</th></tr></thead>
              <tbody>{runs.data.map((r) => (
                <tr key={r.id}><td>{officer ? <button className="link" onClick={() => open(r.period)}>{r.period}</button> : r.period}</td><td><Status value={r.status} /></td>
                  <td className="num">{r.employees}</td><td className="num">{money(r.total_gross)}</td><td className="num">{money(r.total_net)}</td><td className="muted">{r.rules_version}</td></tr>
              ))}</tbody></table></div>
          )
        )}
        {tab === "settlements" && <Settlements />}
        {tab === "payment" && <PaymentLookup self={user.employee_code} />}
        {tab === "statutory" && (
          <>
            {officer && <StatutoryReports />}
            {officer && pol.data?.policy.wppf?.enabled && <Wppf />}
            {can("payroll.fund") && <PfReturns />}
          </>
        )}
        {tab === "settings" && (
          <>
            <PayPolicy canEdit={can("payroll.policy")} />
            {can("payroll.tax") && <TaxSettings />}
          </>
        )}
      </Tabs>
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
  const label = `${year}-${String(month).padStart(2, "0")}`;

  return (
    <section aria-labelledby="run-title">
      <div className="title-row">
        <h3 id="run-title"><span className="ui-num">{label}</span> run</h3>
        {status ? <Status value={status} /> : <StatusBadge>Not started</StatusBadge>}
      </div>
      <Steps steps={STEPS} current={STEP_AT[status ?? ""] ?? 0} label={`Steps of the ${label} run`} />
      {preview.isPending ? <Loading lines={2} label="Calculating…" /> : preview.isError ? <p className="error" role="alert">{errorText(preview.error)}</p> : p && (
        <>
          <div className="ui-stats">
            <StatCard label="People in the calculation" value={p.employees} />
            <StatCard label="Gross (BDT)" value={money(p.total_gross)} />
            <StatCard label="Net (BDT)" value={money(p.total_net)} />
          </div>
          {p.stored_run && <p>Stored run: {p.stored_run.records} records, {p.stored_run.matches} match the calculation, {p.stored_run.employees_with_differences} differ.</p>}
          {p.left_out.length > 0 && <p className="ui-callout info">Paid by hand (joined or left mid-month): {p.left_out.map((x) => x.employee_code + (x.benefit_lines?.length
            ? ` (benefit plans: ${x.benefit_lines.map((b) => `${b.kind === "benefit_allowance" ? "+" : "−"}${money(b.amount)}`).join(", ")})` : "")).join(", ")}</p>}
        </>
      )}
      {diffs.data && diffs.data.count > 0 && (
        <>
          <p className="ui-callout bad" role="alert">{diffs.data.count} difference(s) between the stored run and the rules. Validation is refused until they are fixed.</p>
          <div className="table-wrap"><table className="grid"><thead><tr><th>Employee</th><th>Problem</th><th className="num">Difference (BDT)</th><th>Detail</th></tr></thead>
            <tbody>{diffs.data.discrepancies.map((d, i) => (
              <tr key={i}><td>{d.employee_code}</td><td>{humanize(d.kind)}</td><td className="num">{money(d.difference)}</td><td>{d.detail}</td></tr>
            ))}</tbody></table></div>
          <p className="muted">{diffs.data.note}</p>
        </>
      )}
      {(actions.length > 0 || status === "approved" || status === "handed_to_finance") && (
        <div className="buttons">
          {actions.map(([s, label]) => <button key={s} className={s === "prepare" || s === "reopen" ? "" : "primary"} disabled={step.isPending || (s === "validate" && (diffs.data?.count ?? 0) > 0)} onClick={() => { exp.reset(); step.mutate(s); }}>{label}</button>)}
          {(status === "approved" || status === "handed_to_finance") && <button disabled={exp.isPending} onClick={() => exp.mutate()}>Export CSV</button>}
        </div>
      )}
      {(step.error ?? exp.error) && <p className="error" role="alert">{errorText(step.error ?? exp.error)}</p>}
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
      <h3>Gratuity provision {p && <span className="muted ui-num">as of {p.as_of}</span>}</h3>
      {q.isPending ? <Loading lines={2} label="Calculating…" /> : q.isError ? <p className="error">{errorText(q.error)}</p> : p && (
        <>
          <div className="ui-stats">
            <StatCard label="Liability at the month end (BDT)" value={money(p.liability)} />
            <StatCard label="Previous month end (BDT)" value={money(p.previous)} />
            <StatCard label="Movement (BDT)" value={money(p.movement)} />
          </div>
          {p.people.length > 0 && (
            <div className="table-wrap"><table className="grid"><thead><tr><th>Employee</th><th className="num">Years</th><th className="num">Base</th><th className="num">Provision</th><th className="num">Previous</th><th className="num">Change</th></tr></thead>
              <tbody>{p.people.map((x) => (
                <tr key={x.employee_code}><td>{x.employee_code} <span className="muted">{x.employee_name}</span></td><td className="num">{x.years}</td><td className="num">{money(x.base)}</td>
                  <td className="num">{money(x.amount)}</td><td className="num">{money(x.previous)}</td><td className="num">{money(x.change)}</td></tr>))}</tbody></table></div>
          )}
          <p className="muted">{p.note}</p>
        </>
      )}
    </section>
  );
}
