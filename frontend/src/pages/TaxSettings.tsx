import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { TaxCategory, TaxRules } from "../types";
import EmptyState from "../components/ui/EmptyState";

const CATEGORIES: TaxCategory[] = ["general", "female_or_senior", "disabled", "third_gender", "freedom_fighter"];
const num = (v: string) => Number(v) || 0;
/** Starting point when no year is on record: every number is zero until someone enters the law's figures. */
const BLANK: TaxRules = {
  thresholds: { general: 0, female_or_senior: 0, disabled: 0, third_gender: 0, freedom_fighter: 0 }, parent_of_disabled_extra: 0, senior_age: 65,
  slabs: [{ size: null, rate: 0 }], salary_exempt_fraction: 0, salary_exempt_cap: 0, minimum_tax: 0,
  rebate: { percent_of_income: 0, percent_of_investment: 0, cap: 0 }, employer_pf_taxable: false,
};

/** Salary tax rules for each income year (July to June). The government changes them each budget, so they are entered here, never in code.
 *  Payroll works out each month's deduction from them; a change applies to drafts when recalculated. */
export default function TaxSettings() {
  const qc = useQueryClient();
  const years = useQuery({ queryKey: ["payroll", "tax-years"], queryFn: api.taxYears });
  const [code, setCode] = useState("");
  const [r, setR] = useState<TaxRules | null>(null);
  const [source, setSource] = useState("");
  useEffect(() => {
    if (!years.data || r) return;
    const y = years.data[0];
    if (y) { setCode(y.code); setR(y.rules); setSource(y.source); } else setR(BLANK);
  }, [years.data, r]);
  const pick = (c: string) => {
    const y = years.data?.find((x) => x.code === c);
    setCode(c); save.reset();
    if (y) { setR(y.rules); setSource(y.source); }  // a new code starts from the numbers on screen
  };
  const save = useMutation({ mutationFn: () => api.saveTaxYear(code.trim(), r!, source.trim()), onSuccess: () => qc.invalidateQueries({ queryKey: ["payroll"] }) });
  if (years.isPending) return <p className="muted">Loading tax years…</p>;
  if (years.isError) return <p className="error">{errorText(years.error)}</p>;
  return (
    <section>
      <h3>Salary tax</h3>
      <p className="muted">Enter each income year's rules from the Finance Act. Saved years: {years.data.map((y) => y.code).join(", ") || "none"}.</p>
      {r && (
        <form className="form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <label>Income year<input required pattern="\d{4}-\d{2}" list="tax-years" value={code} onChange={(e) => pick(e.target.value)} />
            <datalist id="tax-years">{years.data.map((y) => <option key={y.code} value={y.code} />)}</datalist></label>
          <label className="wide">Source (law or circular the numbers come from)<input required minLength={3} maxLength={300} value={source} onChange={(e) => setSource(e.target.value)} /></label>
          <fieldset className="wide"><legend>Tax-free threshold (BDT a year)</legend>
            {CATEGORIES.map((c) => <label key={c}>{humanize(c)}<input type="number" min={0} value={r.thresholds[c]} onChange={(e) => setR({ ...r, thresholds: { ...r.thresholds, [c]: num(e.target.value) } })} /></label>)}
            <label>Extra for a parent of a disabled child<input type="number" min={0} value={r.parent_of_disabled_extra} onChange={(e) => setR({ ...r, parent_of_disabled_extra: num(e.target.value) })} /></label>
            <label>Senior from age<input type="number" min={50} max={80} value={r.senior_age} onChange={(e) => setR({ ...r, senior_age: num(e.target.value) })} /></label>
          </fieldset>
          <fieldset className="wide"><legend>Slabs above the threshold (empty size = the rest)</legend>
            {r.slabs.map((s, i) => (
              <span key={i} className="row">
                <label>Next (BDT)<input type="number" min={1} value={s.size ?? ""} onChange={(e) => setR({ ...r, slabs: r.slabs.map((x, j) => j === i ? { ...x, size: e.target.value ? num(e.target.value) : null } : x) })} /></label>
                <label>Rate (%)<input type="number" min={0} max={60} step={0.5} value={s.rate} onChange={(e) => setR({ ...r, slabs: r.slabs.map((x, j) => j === i ? { ...x, rate: num(e.target.value) } : x) })} /></label>
                {r.slabs.length > 1 && <button type="button" onClick={() => setR({ ...r, slabs: r.slabs.filter((_, j) => j !== i) })}>Remove</button>}
              </span>))}
            {r.slabs.length < 10 && <button type="button" onClick={() => setR({ ...r, slabs: [...r.slabs.slice(0, -1), { size: 500000, rate: r.slabs.at(-1)?.rate ?? 10 }, ...r.slabs.slice(-1)] })}>Add slab</button>}
          </fieldset>
          <fieldset className="wide"><legend>Exemption, minimum tax and rebate</legend>
            <label>Salary exempt (% of income)<input type="number" min={0} max={100} step={0.01} value={Math.round(r.salary_exempt_fraction * 10000) / 100}
              onChange={(e) => setR({ ...r, salary_exempt_fraction: num(e.target.value) / 100 })} /></label>
            <label>Exemption cap (BDT)<input type="number" min={0} value={r.salary_exempt_cap} onChange={(e) => setR({ ...r, salary_exempt_cap: num(e.target.value) })} /></label>
            <label>Minimum tax (BDT, when above the threshold)<input type="number" min={0} value={r.minimum_tax} onChange={(e) => setR({ ...r, minimum_tax: num(e.target.value) })} /></label>
            <label>Rebate: % of taxable income<input type="number" min={0} max={100} step={0.5} value={r.rebate.percent_of_income} onChange={(e) => setR({ ...r, rebate: { ...r.rebate, percent_of_income: num(e.target.value) } })} /></label>
            <label>Rebate: % of investment<input type="number" min={0} max={100} step={0.5} value={r.rebate.percent_of_investment} onChange={(e) => setR({ ...r, rebate: { ...r.rebate, percent_of_investment: num(e.target.value) } })} /></label>
            <label>Rebate cap (BDT)<input type="number" min={0} value={r.rebate.cap} onChange={(e) => setR({ ...r, rebate: { ...r.rebate, cap: num(e.target.value) } })} /></label>
            <label className="check"><input type="checkbox" checked={r.employer_pf_taxable} onChange={(e) => setR({ ...r, employer_pf_taxable: e.target.checked })} /> Company's provident fund share is taxable</label>
          </fieldset>
          <div className="buttons"><button className="primary" disabled={save.isPending}>Save {code}</button></div>
          {save.isError && <p className="error wide">{errorText(save.error)}</p>}
          {save.isSuccess && <p className="wide" role="status">{save.data.created ? "Added" : "Saved"} {save.data.code}. {save.data.note}</p>}
        </form>
      )}
      {code && <TaxProfiles year={code} />}
    </section>
  );
}

/** Per-person facts the tax depends on: category (empty = from gender and age), a disabled child, and declared investment for the rebate. */
function TaxProfiles({ year }: { year: string }) {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["payroll", "tax-profiles", year], queryFn: () => api.taxProfiles(year), enabled: /^\d{4}-\d{2}$/.test(year) });
  const [f, setF] = useState({ code: "", category: "" as TaxCategory | "", parent: false, investment: "" });
  const save = useMutation({
    mutationFn: () => api.saveTaxProfile(f.code.trim().toUpperCase(), year, { category: f.category || null, parent_of_disabled: f.parent, declared_investment: num(f.investment) }),
    onSuccess: () => { setF({ code: "", category: "", parent: false, investment: "" }); qc.invalidateQueries({ queryKey: ["payroll"] }); },
  });
  return (
    <>
      <h4>Tax profiles for {year}</h4>
      {list.isError ? <p className="error">{errorText(list.error)}</p> : list.data?.length ? (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Employee</th><th>Category</th><th>Parent of a disabled child</th><th>Declared investment (BDT)</th><th></th></tr></thead>
          <tbody>{list.data.map((p) => (
            <tr key={p.employee_code}><td>{p.employee_code} <span className="muted">{p.employee_name}</span></td><td>{p.category ? humanize(p.category) : "From gender and age"}</td>
              <td>{p.parent_of_disabled ? "Yes" : "No"}</td><td>{p.declared_investment.toLocaleString("en-BD")}</td>
              <td><button type="button" className="link" onClick={() => setF({ code: p.employee_code, category: p.category ?? "", parent: p.parent_of_disabled, investment: String(p.declared_investment) })}>Edit</button></td></tr>
          ))}</tbody></table></div>
      ) : <EmptyState title="No profiles: everyone is taxed by gender and age, with no investment rebate." />}
      <form className="form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
        <label>Employee code<input required pattern="EMP-[0-9]{1,6}" value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} /></label>
        <label>Category<select value={f.category} onChange={(e) => setF({ ...f, category: e.target.value as TaxCategory | "" })}>
          <option value="">From gender and age</option>{CATEGORIES.map((c) => <option key={c} value={c}>{humanize(c)}</option>)}</select></label>
        <label>Declared investment (BDT)<input type="number" min={0} value={f.investment} onChange={(e) => setF({ ...f, investment: e.target.value })} /></label>
        <label className="check"><input type="checkbox" checked={f.parent} onChange={(e) => setF({ ...f, parent: e.target.checked })} /> Parent of a disabled child</label>
        <div className="buttons"><button disabled={save.isPending}>Save profile</button></div>
        {save.isError && <p className="error wide">{errorText(save.error)}</p>}
      </form>
    </>
  );
}
