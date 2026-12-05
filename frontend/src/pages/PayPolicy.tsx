import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { FileColumn, FileField, GratuityTier, JournalAccount, PayBase, PayPolicy as Policy, Separation } from "../types";

export const SEPARATIONS: Separation[] = ["resignation", "termination", "dismissal", "retirement", "death", "contract_end"];
const RATINGS = ["5", "4", "3", "2", "1"] as const;
const FIELDS: FileField[] = ["routing_number", "account_number", "account_name", "wallet_provider", "wallet_number", "amount", "reference", "employee_code"];
const ACCOUNTS: [JournalAccount, string][] = [["salary_expense", "Salaries (expense)"], ["employer_pf_expense", "Company's provident fund share (expense)"],
  ["net_pay_payable", "Net salary payable"], ["tax_payable", "Tax deducted payable"], ["pf_payable", "Provident fund payable"], ["other_deductions", "Recoveries and other deductions"],
  ["reimbursement_expense", "Claims reimbursed (expense)"], ["staff_loans_receivable", "Staff loans (receivable)"],
  ["benefit_premiums_payable", "Insurance premiums deducted, owed to the insurer"], ["gratuity_expense", "Gratuity provision (expense)"], ["gratuity_liability", "Gratuity provision (liability)"]];
// Policies saved before claims, loans and benefit plans existed lack these sections.
const withDefaults = (p: Policy): Policy => ({ ...p,
  journal_accounts: { reimbursement_expense: "5120", staff_loans_receivable: "1150",
    benefit_premiums_payable: "2140", gratuity_expense: "5130", gratuity_liability: "2150", ...(p.journal_accounts as Partial<Record<JournalAccount, string>>) } as Record<JournalAccount, string>,
  claims: p.claims ?? { enabled: false, hr_approval_above: 5000, expense_max_per_claim: 20000, medical_yearly_cap: 30000, claim_within_days: 60 },
  loans: p.loans ?? { enabled: false, max_multiple_of_basic: 3, max_months: 12, max_instalment_percent_of_gross: 25 } });
type Section = "salary_structure" | "provident_fund" | "gratuity" | "festival_bonus" | "performance_bonus" | "profit_bonus";

/** The company's pay policy: salary structure, which benefits it offers and how each is worked out. The HR manager edits it; the payroll
 *  officer reads it. Each save is a new version. A preset only fills the form; nothing changes until it is saved. */
export default function PayPolicy({ canEdit }: { canEdit: boolean }) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["pay-policy"], queryFn: api.payPolicy });
  const [p, setP] = useState<Policy | null>(null);
  const [preset, setPreset] = useState("");
  useEffect(() => { if (q.data) setP(withDefaults(q.data.policy)); }, [q.data]);
  const save = useMutation({
    mutationFn: () => api.savePayPolicy(p!),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["pay-policy"] }); qc.invalidateQueries({ queryKey: ["payroll"] }); },
  });
  const load = useMutation({ mutationFn: () => api.payPolicyPreset(preset), onSuccess: (x) => { save.reset(); setP(withDefaults(x)); } });
  if (q.isPending) return <p className="muted">Loading the pay policy…</p>;
  if (q.isError) return <p className="error">{errorText(q.error)}</p>;
  if (!p) return null;
  const num = (v: string) => Number(v) || 0;
  const set = <K extends Section>(k: K, v: Partial<Policy[K]>) => setP({ ...p, [k]: { ...p[k], ...v } });
  const off = !canEdit;  // also set on the legend checkboxes: a fieldset does not disable what is inside its <legend>
  const w = p.wppf, pfl = p.payment_files, ot = p.overtime, le = p.leave_encashment, cl = p.claims, ln = p.loans;
  const st = p.salary_structure, pf = p.provident_fund, g = p.gratuity, fb = p.festival_bonus, pb = p.performance_bonus, rb = p.profit_bonus;
  const base = (value: PayBase, onChange: (b: PayBase) => void, label = "Worked out on") => (
    <label>{label}<select value={value} onChange={(e) => onChange(e.target.value as PayBase)}><option value="basic">Basic salary</option><option value="gross">Gross salary</option></select></label>
  );
  const enable = (k: Section & keyof Policy, label: string) => {
    const s = p[k] as { enabled: boolean };
    return <legend><label className="check"><input type="checkbox" disabled={off} checked={s.enabled} onChange={(e) => set(k, { enabled: e.target.checked } as never)} /> {label}</label></legend>;
  };
  return (
    <section>
      <h3>Pay policy <span className="muted">· version {q.data.version}{q.data.set_by && `, set by ${q.data.set_by} on ${q.data.set_at?.slice(0, 10)}`}</span></h3>
      <p className="muted">Turn on only what your company offers. The numbers are the company's decision; HR/legal confirm them against the Labour Act.</p>
      {canEdit && (
        <div className="form">
          <label>Start from a preset<select value={preset} onChange={(e) => setPreset(e.target.value)}>
            <option value="">Choose…</option>{q.data.presets.map((n) => <option key={n} value={n}>{humanize(n)}</option>)}</select></label>
          <div className="buttons"><button type="button" disabled={!preset || load.isPending} onClick={() => load.mutate()}>Load into the form</button></div>
          {load.isSuccess && <p className="wide muted" role="status">Preset loaded. Check every number, then save.</p>}
          {load.isError && <p className="error wide">{errorText(load.error)}</p>}
        </div>
      )}
      <form className="form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
        <fieldset className="wide" disabled={off}>
          <legend>Salary structure (how a gross salary splits)</legend>
          <label>Method<select value={st.method} onChange={(e) => set("salary_structure", { method: e.target.value as Policy["salary_structure"]["method"] })}>
            <option value="percent_of_gross">Percentages of gross</option><option value="fixed_allowances">Fixed allowances, house rent on basic</option></select></label>
          {st.method === "percent_of_gross" ? <>
            <label>Basic (% of gross)<input type="number" min={1} max={100} step={0.5} value={st.basic_percent} onChange={(e) => set("salary_structure", { basic_percent: num(e.target.value) })} /></label>
            <label>House rent (% of gross)<input type="number" min={0} max={100} step={0.5} value={st.house_rent_percent} onChange={(e) => set("salary_structure", { house_rent_percent: num(e.target.value) })} /></label>
            <label>Medical (% of gross)<input type="number" min={0} max={100} step={0.5} value={st.medical_percent} onChange={(e) => set("salary_structure", { medical_percent: num(e.target.value) })} /></label>
            <p className="muted wide">Conveyance is the rest: {Math.max(100 - st.basic_percent - st.house_rent_percent - st.medical_percent, 0)}%.</p>
          </> : <>
            <label>House rent (% of basic)<input type="number" min={0} max={200} step={0.5} value={st.house_rent_percent_of_basic} onChange={(e) => set("salary_structure", { house_rent_percent_of_basic: num(e.target.value) })} /></label>
            <label>Medical (BDT a month)<input type="number" min={0} value={st.fixed_medical} onChange={(e) => set("salary_structure", { fixed_medical: num(e.target.value) })} /></label>
            <label>Conveyance and food (BDT a month)<input type="number" min={0} value={st.fixed_conveyance} onChange={(e) => set("salary_structure", { fixed_conveyance: num(e.target.value) })} /></label>
            <p className="muted wide">Basic = (gross − medical − conveyance) ÷ (1 + house rent %).</p>
          </>}
        </fieldset>
        <fieldset className="wide" disabled={off}>
          {enable("provident_fund", "Provident fund")}
          {pf.enabled && <>
            {base(pf.base, (b) => set("provident_fund", { base: b }))}
            <label>Employee share (%)<input type="number" min={0} max={20} step={0.5} value={pf.employee_percent} onChange={(e) => set("provident_fund", { employee_percent: num(e.target.value) })} /></label>
            <label>Company share (%)<input type="number" min={0} max={20} step={0.5} value={pf.employer_percent} onChange={(e) => set("provident_fund", { employer_percent: num(e.target.value) })} /></label>
            <label>Company share is paid out after (years)<input type="number" min={0} max={10} value={pf.employer_share_vests_after_years} onChange={(e) => set("provident_fund", { employer_share_vests_after_years: num(e.target.value) })} /></label>
            <label>Members<select value={pf.members} onChange={(e) => set("provident_fund", { members: e.target.value as "all" | "confirmed" })}>
              <option value="confirmed">Confirmed staff (not on probation)</option><option value="all">Everyone</option></select></label>
          </>}
        </fieldset>
        <fieldset className="wide" disabled={off}>
          {enable("gratuity", "Gratuity")}
          {g.enabled && <>
            {base(g.base, (b) => set("gratuity", { base: b }))}
            <label>From (years of service)<input type="number" min={0} max={10} value={g.min_service_years} onChange={(e) => set("gratuity", { min_service_years: num(e.target.value) })} /></label>
            <label>A part year counts as a year after (months; empty = never)<input type="number" min={1} max={11} value={g.count_part_year_over_months ?? ""}
              onChange={(e) => set("gratuity", { count_part_year_over_months: e.target.value ? num(e.target.value) : null })} /></label>
            <fieldset className="wide"><legend>Days of the base per year of service (30 days = one month; the tier reached applies to every year)</legend>
              <Tiers tiers={g.tiers} onChange={(tiers) => set("gratuity", { tiers })} />
            </fieldset>
            <fieldset className="wide"><legend>Own scale by how the person leaves (otherwise the scale above)</legend>
              {SEPARATIONS.filter((s) => !g.not_for.includes(s)).map((s) => {
                const own = g.by_separation?.[s];
                const put = (v: GratuityTier[] | undefined) => {
                  const next = { ...(g.by_separation ?? {}) };
                  if (v) next[s] = v; else delete next[s];
                  set("gratuity", { by_separation: next });
                };
                return (
                  <div key={s}>
                    <label className="check"><input type="checkbox" checked={!!own} onChange={(e) => put(e.target.checked ? g.tiers.map((t) => ({ ...t })) : undefined)} /> {humanize(s)}</label>
                    {own && <Tiers tiers={own} onChange={put} />}
                  </div>
                );
              })}
            </fieldset>
            <fieldset><legend>Not paid on</legend>{SEPARATIONS.map((s) => (
              <label key={s} className="check"><input type="checkbox" checked={g.not_for.includes(s)}
                onChange={(e) => {
                  const own = { ...(g.by_separation ?? {}) };
                  if (e.target.checked) delete own[s];  // nothing is paid on it: its own scale would be dead, hidden config
                  set("gratuity", { not_for: e.target.checked ? [...g.not_for, s] : g.not_for.filter((x) => x !== s), by_separation: own });
                }} /> {humanize(s)}</label>))}
            </fieldset>
          </>}
        </fieldset>
        <fieldset className="wide" disabled={off}>
          {enable("festival_bonus", "Festival bonus")}
          {fb.enabled && <>
            {base(fb.base, (b) => set("festival_bonus", { base: b }))}
            <label>Months of the base, per festival<input type="number" min={0.5} max={3} step={0.5} value={fb.months} onChange={(e) => set("festival_bonus", { months: num(e.target.value) })} /></label>
            <label>After (months of service)<input type="number" min={0} max={24} value={fb.min_service_months} onChange={(e) => set("festival_bonus", { min_service_months: num(e.target.value) })} /></label>
          </>}
        </fieldset>
        <fieldset className="wide" disabled={off}>
          {enable("performance_bonus", "Performance bonus")}
          {pb.enabled && <>
            {base(pb.base, (b) => set("performance_bonus", { base: b }))}
            {RATINGS.map((r) => (
              <label key={r}>Rating {r} (months)<input type="number" min={0} max={12} step={0.5} value={pb.months_by_rating[r] ?? 0}
                onChange={(e) => set("performance_bonus", { months_by_rating: { ...pb.months_by_rating, [r]: num(e.target.value) } })} /></label>))}
          </>}
        </fieldset>
        <fieldset className="wide" disabled={off}>
          {enable("profit_bonus", "Profit bonus")}
          {rb.enabled && <>
            <label>How<select value={rb.method} onChange={(e) => set("profit_bonus", { method: e.target.value as Policy["profit_bonus"]["method"] })}>
              <option value="months_of_base">Months of the base</option><option value="equal_share_of_pool">Equal share of a pool</option></select></label>
            {rb.method === "months_of_base" && <>
              {base(rb.base, (b) => set("profit_bonus", { base: b }))}
              <label>Months<input type="number" min={0.5} max={12} step={0.5} value={rb.months} onChange={(e) => set("profit_bonus", { months: num(e.target.value) })} /></label>
            </>}
            <label>After (months of service)<input type="number" min={0} max={24} value={rb.min_service_months} onChange={(e) => set("profit_bonus", { min_service_months: num(e.target.value) })} /></label>
          </>}
        </fieldset>
        <fieldset className="wide" disabled={off}>
          <legend><label className="check"><input type="checkbox" disabled={off} checked={ot.enabled} onChange={(e) => setP({ ...p, overtime: { ...ot, enabled: e.target.checked } })} /> Overtime pay</label></legend>
          {ot.enabled && <>
            <p className="muted wide">Minutes come from attendance (after the shift ends, and all time worked on a rostered day off). Confirm the rate and limits with legal.</p>
            {base(ot.base, (b) => setP({ ...p, overtime: { ...ot, base: b } }), "Hourly rate from")}
            <label>Rate (times the hourly rate)<input type="number" min={1} max={4} step={0.25} value={ot.multiplier} onChange={(e) => setP({ ...p, overtime: { ...ot, multiplier: num(e.target.value) } })} /></label>
            <label>Hours in a month (for the hourly rate)<input type="number" min={100} max={300} value={ot.hours_per_month} onChange={(e) => setP({ ...p, overtime: { ...ot, hours_per_month: num(e.target.value) } })} /></label>
            <label>For designation level and below<input type="number" min={1} max={5} value={ot.max_level} onChange={(e) => setP({ ...p, overtime: { ...ot, max_level: num(e.target.value) } })} /></label>
            <label>At most a day (minutes; 0 = no limit)<input type="number" min={0} max={720} step={15} value={ot.daily_cap_minutes} onChange={(e) => setP({ ...p, overtime: { ...ot, daily_cap_minutes: num(e.target.value) } })} /></label>
            <label>At most a week (minutes; 0 = no limit)<input type="number" min={0} max={4000} step={30} value={ot.weekly_cap_minutes} onChange={(e) => setP({ ...p, overtime: { ...ot, weekly_cap_minutes: num(e.target.value) } })} /></label>
            <label className="check"><input type="checkbox" checked={ot.requires_approval} onChange={(e) => setP({ ...p, overtime: { ...ot, requires_approval: e.target.checked } })} /> Only overtime the line manager approved</label>
          </>}
        </fieldset>
        <fieldset className="wide" disabled={off}>
          <legend><label className="check"><input type="checkbox" disabled={off} checked={le.enabled} onChange={(e) => setP({ ...p, leave_encashment: { ...le, enabled: e.target.checked } })} /> Yearly leave encashment</label></legend>
          {le.enabled && <>
            <p className="muted wide">After the leave year ends, unused days above what carries forward are paid instead of lost. The HR manager approves each year's payment.</p>
            <label>Leave type<input required maxLength={20} value={le.leave_type} onChange={(e) => setP({ ...p, leave_encashment: { ...le, leave_type: e.target.value } })} /></label>
            <label>At most (days a year)<input type="number" min={0} max={60} value={le.max_days} onChange={(e) => setP({ ...p, leave_encashment: { ...le, max_days: num(e.target.value) } })} /></label>
            {base(le.base, (b) => setP({ ...p, leave_encashment: { ...le, base: b } }), "A day is worth")}
            <label>Days in a month (a day = base ÷ this)<input type="number" min={26} max={31} value={le.days_per_month} onChange={(e) => setP({ ...p, leave_encashment: { ...le, days_per_month: num(e.target.value) } })} /></label>
          </>}
        </fieldset>
        <fieldset className="wide" disabled={off}>
          <legend><label className="check"><input type="checkbox" disabled={off} checked={cl.enabled} onChange={(e) => setP({ ...p, claims: { ...cl, enabled: e.target.checked } })} /> Expense and medical claims</label></legend>
          {cl.enabled && <>
            <p className="muted wide">Staff claim with a receipt; the line manager approves, and approved claims are paid with the next salary.</p>
            <label>The HR manager also approves above (BDT per claim)<input type="number" min={0} step={500} value={cl.hr_approval_above} onChange={(e) => setP({ ...p, claims: { ...cl, hr_approval_above: num(e.target.value) } })} /></label>
            <label>Expense: at most a claim (BDT)<input type="number" min={0} step={500} value={cl.expense_max_per_claim} onChange={(e) => setP({ ...p, claims: { ...cl, expense_max_per_claim: num(e.target.value) } })} /></label>
            <label>Medical: at most a calendar year (BDT per employee, shared with dependants)<input type="number" min={0} step={1000} value={cl.medical_yearly_cap} onChange={(e) => setP({ ...p, claims: { ...cl, medical_yearly_cap: num(e.target.value) } })} /></label>
            <label>Claim within (days of spending)<input type="number" min={7} max={365} value={cl.claim_within_days} onChange={(e) => setP({ ...p, claims: { ...cl, claim_within_days: num(e.target.value) } })} /></label>
          </>}
        </fieldset>
        <fieldset className="wide" disabled={off}>
          <legend><label className="check"><input type="checkbox" disabled={off} checked={ln.enabled} onChange={(e) => setP({ ...p, loans: { ...ln, enabled: e.target.checked } })} /> Salary loans</label></legend>
          {ln.enabled && <>
            <p className="muted wide">Interest-free, repaid in equal monthly salary deductions; the HR manager approves. Any balance at exit is deducted from the final settlement.
              Confirm with legal against the Labour Act limit on deductions from wages.</p>
            <label>At most (times basic salary)<input type="number" min={0.5} max={12} step={0.5} value={ln.max_multiple_of_basic} onChange={(e) => setP({ ...p, loans: { ...ln, max_multiple_of_basic: num(e.target.value) } })} /></label>
            <label>Repaid over at most (months)<input type="number" min={1} max={36} value={ln.max_months} onChange={(e) => setP({ ...p, loans: { ...ln, max_months: num(e.target.value) } })} /></label>
            <label>Instalment at most (% of gross)<input type="number" min={0.5} max={50} step={0.5} value={ln.max_instalment_percent_of_gross} onChange={(e) => setP({ ...p, loans: { ...ln, max_instalment_percent_of_gross: num(e.target.value) } })} /></label>
          </>}
        </fieldset>
        <fieldset className="wide" disabled={off}>
          <legend>Separation pay (paid at exit)</legend>
          {base(p.separation_pay_base, (b) => setP({ ...p, separation_pay_base: b }), "Months of")}
          {SEPARATIONS.map((s) => (
            <label key={s}>{humanize(s)}<input type="number" min={0} max={24} step={0.5} value={p.separation_pay_months[s] ?? 0}
              onChange={(e) => setP({ ...p, separation_pay_months: { ...p.separation_pay_months, [s]: num(e.target.value) } })} /></label>
          ))}
        </fieldset>
        <fieldset className="wide" disabled={off}>
          <legend>Adjustments</legend>
          <label>Need the HR manager's approval above (BDT per person; 0 = always)<input type="number" min={0} step={500} value={p.adjustment_approval_above}
            onChange={(e) => setP({ ...p, adjustment_approval_above: num(e.target.value) })} /></label>
        </fieldset>
        <fieldset className="wide" disabled={off}>
          <legend><label className="check"><input type="checkbox" disabled={off} checked={w.enabled} onChange={(e) => setP({ ...p, wppf: { ...w, enabled: e.target.checked } })} /> Workers' profit participation fund</label></legend>
          {w.enabled && <>
            <p className="muted wide">For companies the Labour Act covers (chapter XV). Confirm each number with legal; 100% export-oriented and some other companies follow other rules.</p>
            <label>% of net profit<input type="number" min={0.5} max={20} step={0.5} value={w.percent_of_profit} onChange={(e) => setP({ ...p, wppf: { ...w, percent_of_profit: num(e.target.value) } })} /></label>
            <label>Participation fund (%)<input type="number" min={0} max={100} value={w.participation_percent} onChange={(e) => setP({ ...p, wppf: { ...w, participation_percent: num(e.target.value) } })} /></label>
            <label>Welfare fund (%)<input type="number" min={0} max={100} value={w.welfare_percent} onChange={(e) => setP({ ...p, wppf: { ...w, welfare_percent: num(e.target.value) } })} /></label>
            <label>Welfare foundation fund (%)<input type="number" min={0} max={100} value={w.foundation_percent} onChange={(e) => setP({ ...p, wppf: { ...w, foundation_percent: num(e.target.value) } })} /></label>
            <label>Paid in cash (% of the participation fund)<input type="number" min={0} max={100} step={0.01} value={w.cash_percent_of_participation}
              onChange={(e) => setP({ ...p, wppf: { ...w, cash_percent_of_participation: num(e.target.value) } })} /></label>
            <label>After (months of service in the year)<input type="number" min={0} max={24} value={w.min_service_months} onChange={(e) => setP({ ...p, wppf: { ...w, min_service_months: num(e.target.value) } })} /></label>
            <label className="wide">Left out: owners, partners and directors (employee codes, comma-separated)<input value={w.excluded_codes.join(", ")}
              onChange={(e) => setP({ ...p, wppf: { ...w, excluded_codes: e.target.value.split(/[\s,]+/).map((x) => x.toUpperCase()).filter(Boolean) } })} /></label>
          </>}
        </fieldset>
        <fieldset className="wide" disabled={off}>
          <legend>Journal account codes</legend>
          {ACCOUNTS.map(([k, label]) => <label key={k}>{label}<input required maxLength={20} value={p.journal_accounts[k]} onChange={(e) => setP({ ...p, journal_accounts: { ...p.journal_accounts, [k]: e.target.value } })} /></label>)}
        </fieldset>
        <fieldset className="wide" disabled={off}>
          <legend>Payment file layout (as your bank asks)</legend>
          <label>Separator<select value={pfl.delimiter} onChange={(e) => setP({ ...p, payment_files: { ...pfl, delimiter: e.target.value as typeof pfl.delimiter } })}>
            <option value=",">Comma</option><option value=";">Semicolon</option><option value="|">Bar</option><option value="tab">Tab</option></select></label>
          <label>Reference ({"{period}"} = the month)<input required maxLength={40} value={pfl.reference} onChange={(e) => setP({ ...p, payment_files: { ...pfl, reference: e.target.value } })} /></label>
          <label className="check"><input type="checkbox" checked={pfl.header_row} onChange={(e) => setP({ ...p, payment_files: { ...pfl, header_row: e.target.checked } })} /> First row names the columns</label>
          {(["bank_columns", "wallet_columns"] as const).map((k) => (
            <fieldset key={k} className="wide"><legend>{k === "bank_columns" ? "Bank file columns" : "Wallet file columns"}</legend>
              {pfl[k].map((c, i) => {
                const put = (x: Partial<FileColumn>) => setP({ ...p, payment_files: { ...pfl, [k]: pfl[k].map((y, j) => j === i ? { ...y, ...x } : y) } });
                return (
                  <span key={i} className="row">
                    <label>Header<input required maxLength={40} value={c.header} onChange={(e) => put({ header: e.target.value })} /></label>
                    <label>Holds<select value={c.field} onChange={(e) => put({ field: e.target.value as FileField })}>{FIELDS.map((f) => <option key={f} value={f}>{humanize(f)}</option>)}</select></label>
                    {pfl[k].length > 2 && <button type="button" onClick={() => setP({ ...p, payment_files: { ...pfl, [k]: pfl[k].filter((_, j) => j !== i) } })}>Remove</button>}
                  </span>);
              })}
              {pfl[k].length < 12 && <button type="button" onClick={() => setP({ ...p, payment_files: { ...pfl, [k]: [...pfl[k], { header: "Column", field: "employee_code" }] } })}>Add column</button>}
            </fieldset>
          ))}
        </fieldset>
        {canEdit && <div className="buttons"><button className="primary" disabled={save.isPending}>Save policy</button></div>}
        {save.isError && <p className="error wide">{errorText(save.error)}</p>}
        {save.isSuccess && <p className="wide" role="status">{save.data.changed ? `Saved as version ${save.data.version}.` : "No change."}</p>}
      </form>
    </section>
  );
}

/** Gratuity tiers edited in days a year (stored as months of 30 days, so 14 days keeps its exact value). */
function Tiers({ tiers, onChange }: { tiers: GratuityTier[]; onChange: (t: GratuityTier[]) => void }) {
  const num = (v: string) => Number(v) || 0;
  const at = (i: number, v: Partial<GratuityTier>) => onChange(tiers.map((x, j) => (j === i ? { ...x, ...v } : x)));
  return (
    <>
      {tiers.map((t, i) => (
        <span key={i} className="row">
          <label>From year<input type="number" min={0} max={40} value={t.from_years} onChange={(e) => at(i, { from_years: num(e.target.value) })} /></label>
          <label>Days a year<input type="number" min={0.5} max={180} step="any" value={Math.round(t.months_per_year * 30 * 100) / 100}
            onChange={(e) => at(i, { months_per_year: num(e.target.value) / 30 })} /></label>
          {tiers.length > 1 && <button type="button" onClick={() => onChange(tiers.filter((_, j) => j !== i))}>Remove</button>}
        </span>))}
      {tiers.length < 5 && <button type="button" onClick={() => onChange([...tiers, { from_years: (tiers.at(-1)?.from_years ?? 0) + 5, months_per_year: 1.5 }])}>Add tier</button>}
    </>
  );
}
