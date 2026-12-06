import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, isoDay } from "../format";
import type { HireIn, OfferTerms } from "../types";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import { Status } from "../components/ui/StatusBadge";

const bdt = (n: number) => `BDT ${n.toLocaleString("en-US")}`;

/** The offer's terms, entered by HR when proposing an offer. Designations of the vacancy's department, with their pay band. */
export function OfferTermsFields({ vacancyCode, terms, onChange }: { vacancyCode: string; terms: OfferTerms; onChange: (t: OfferTerms) => void }) {
  const lists = useQuery({ queryKey: ["masterdata"], queryFn: api.masterData });
  const vac = useQuery({ queryKey: ["vacancy", vacancyCode], queryFn: () => api.vacancy(vacancyCode) });
  const options = lists.data?.designations.filter((d) => !d.department_code || d.department_code === vac.data?.department_code) ?? [];
  const chosen = options.find((d) => d.id === terms.designation_id);
  const set = (k: keyof OfferTerms, v: string | number) => onChange({ ...terms, [k]: v });
  return (
    <>
      <label>Designation
        <select required value={terms.designation_id || ""} onChange={(e) => set("designation_id", Number(e.target.value))}>
          <option value="">Choose…</option>{options.map((d) => <option key={d.id} value={d.id}>{d.title}</option>)}
        </select>
      </label>
      <label>Monthly gross (BDT){chosen?.gross_min != null && <span className="muted"> band {chosen.gross_min.toLocaleString()} to {chosen.gross_max?.toLocaleString()}</span>}
        <input required type="number" min={chosen?.gross_min ?? 1} max={chosen?.gross_max} value={terms.monthly_gross || ""} onChange={(e) => set("monthly_gross", Number(e.target.value))} />
      </label>
      <label>Start date<input required type="date" value={terms.start_date} onChange={(e) => set("start_date", e.target.value)} /></label>
      <label>Probation (months)<input required type="number" min={0} max={6} value={terms.probation_months} onChange={(e) => set("probation_months", Number(e.target.value))} /></label>
    </>
  );
}

/** HR's view of the application's offer: its status and letter, withdrawing it, and turning an accepted offer into an employee record. */
export default function OfferSection({ refKey, canHire }: { refKey: string; canHire: boolean }) {
  const qc = useQueryClient();
  const offer = useQuery({ queryKey: ["offer", refKey], queryFn: () => api.offer(refKey) });
  const refresh = () => ["offer", "application", "vacancy"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
  const [why, setWhy] = useState("");
  const [drawer, setDrawer] = useState<"withdraw" | "hire" | null>(null);
  const [hired, setHired] = useState<{ employee_code: string; next_step: string } | null>(null);
  const withdraw = useMutation({ mutationFn: () => api.withdrawOffer(refKey, why.trim()), onSuccess: () => { setWhy(""); setDrawer(null); refresh(); } });
  if (offer.isPending) return <Loading />;
  if (offer.isError) return <p className="error" role="alert">{errorText(offer.error)}</p>;
  if (!offer.data) return <EmptyState title="No offer yet">An offer appears here once the HR manager approves a proposed offer.</EmptyState>;
  const o = offer.data;
  const canWithdraw = ["approved", "sent"].includes(o.status);
  const canCreate = o.status === "accepted" && canHire && !hired;
  return (
    <section>
      <div className="row-head">
        <div className="title-row"><h3>Offer</h3><Status value={o.status} /></div>
        {(canWithdraw || canCreate) && <div className="buttons">
          {canWithdraw && <button onClick={() => { withdraw.reset(); setDrawer("withdraw"); }}>Withdraw the offer</button>}
          {canCreate && <button className="primary" onClick={() => setDrawer("hire")}>Create the employee record</button>}
        </div>}
      </div>
      {withdraw.isSuccess && <p className="ui-callout info" role="status">Offer withdrawn.</p>}
      {hired && <p className="ui-callout info" role="status">Created <span className="ui-num">{hired.employee_code}</span> (onboarding). {hired.next_step} <Link to={`/people/${hired.employee_code}`}>Open the record</Link></p>}
      <dl className="facts">
        <div><dt>Designation</dt><dd>{o.designation}</dd></div>
        <div><dt>Monthly gross</dt><dd className="ui-num">{bdt(o.monthly_gross)}</dd></div>
        <div><dt>Starts</dt><dd className="ui-num">{o.start_date}</dd></div>
        <div><dt>Probation</dt><dd className="ui-num">{o.probation_months ? `${o.probation_months} months` : "None"}</dd></div>
      </dl>
      <p className="ui-help">
        {o.status === "approved" && "The offer email is being sent."}
        {o.status === "sent" && (o.respond_by < isoDay(new Date())
          ? `Sent ${o.sent_at?.slice(0, 10)}. The answer date (${o.respond_by}) has passed: withdraw this offer before proposing a new one.`
          : `Sent ${o.sent_at?.slice(0, 10)}. The candidate answers through their personal link by ${o.respond_by}.`)}
        {["accepted", "declined"].includes(o.status) && `The candidate ${o.status} on ${o.responded_at?.slice(0, 10)}.`}
        {o.status === "hired" && <>Employee record <Link to={`/people/${o.employee_code}`}>{o.employee_code}</Link> was created.</>}
      </p>
      <details><summary>The letter</summary><pre className="letter">{o.letter}</pre></details>
      <Drawer open={drawer === "withdraw"} title="Withdraw the offer" onClose={() => setDrawer(null)}>
        <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); if (o.status !== "sent" || window.confirm("The candidate has this offer. Withdraw it?")) withdraw.mutate(); }}>
          <label>Reason to withdraw<input required minLength={3} maxLength={200} value={why} onChange={(e) => setWhy(e.target.value)} /></label>
          <div className="buttons"><button className="primary" disabled={withdraw.isPending}>Withdraw the offer</button></div>
          {withdraw.isError && <p className="error" role="alert">{errorText(withdraw.error)}</p>}
        </form>
      </Drawer>
      <Drawer open={drawer === "hire"} title="Create the employee record" onClose={() => setDrawer(null)}>
        <Hire refKey={refKey} onDone={(r) => { setDrawer(null); setHired(r); refresh(); }} />
      </Drawer>
    </section>
  );
}

const EMPTY: HireIn = { email: "", gender: "female", date_of_birth: "", work_location: "Dhaka", employment_type: "permanent" };

/** What HR adds to the accepted offer; the name, department, designation, manager, start date and pay come from the offer. */
function Hire({ refKey, onDone }: { refKey: string; onDone: (r: { employee_code: string; next_step: string }) => void }) {
  const [f, setF] = useState<HireIn>(EMPTY);
  const set = (k: keyof HireIn, v: string) => setF((x) => ({ ...x, [k]: v }));
  const go = useMutation({
    mutationFn: () => api.hire(refKey, Object.fromEntries(Object.entries(f).filter(([, v]) => v !== "")) as unknown as HireIn),
    onSuccess: onDone,
  });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
      <p className="ui-help wide">The name, department, designation, manager, start date and the approved salary come from the offer. The record starts as onboarding.</p>
      <label>Work email<input required type="email" maxLength={120} value={f.email} onChange={(e) => set("email", e.target.value)} /></label>
      <label>Phone (empty: the one from the application)<input minLength={7} maxLength={30} value={f.phone ?? ""} onChange={(e) => set("phone", e.target.value)} /></label>
      <label>Gender<select value={f.gender} onChange={(e) => set("gender", e.target.value)}><option value="female">Female</option><option value="male">Male</option><option value="other">Other</option></select></label>
      <label>Date of birth<input required type="date" value={f.date_of_birth} onChange={(e) => set("date_of_birth", e.target.value)} /></label>
      <label>Work location<input required maxLength={30} value={f.work_location} onChange={(e) => set("work_location", e.target.value)} /></label>
      <label>Employment type<select value={f.employment_type} onChange={(e) => set("employment_type", e.target.value)}><option value="permanent">Permanent</option><option value="contract">Contract</option></select></label>
      {f.employment_type === "contract" && <label>Contract ends<input required type="date" value={f.contract_end ?? ""} onChange={(e) => set("contract_end", e.target.value)} /></label>}
      <p className="ui-help wide">The national ID, tax ID and bank account are stored encrypted.</p>
      <label>National ID<input maxLength={40} autoComplete="off" value={f.nid_number ?? ""} onChange={(e) => set("nid_number", e.target.value)} /></label>
      <label>Tax ID (TIN)<input maxLength={40} autoComplete="off" value={f.tin_number ?? ""} onChange={(e) => set("tin_number", e.target.value)} /></label>
      <label>Bank account<input maxLength={40} autoComplete="off" value={f.bank_account ?? ""} onChange={(e) => set("bank_account", e.target.value)} /></label>
      <div className="buttons wide"><button className="primary" disabled={go.isPending}>Create employee</button></div>
      {go.isError && <p className="error wide" role="alert">{errorText(go.error)}</p>}
    </form>
  );
}
