import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type ChangeEvent, type ReactElement } from "react";
import * as api from "../api";
import { errorText, humanize, isoDay, when } from "../format";
import type { CaseFile, CaseStatus, DisciplinePolicy, Me } from "../types";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";
import Drawer from "../components/ui/Drawer";
import Steps from "../components/ui/Steps";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

export type Step = "assign" | "charge" | "suspend" | "lift-suspension" | "hearing" | "report" | "decide" | "close" | "appeal-decision";

const STATUSES: CaseStatus[] = ["reported", "open", "charged", "hearing", "enquired", "decided", "appealed", "closed"];
const BY_STATUS: Partial<Record<CaseStatus, Step[]>> = {
  reported: ["assign", "close"],
  open: ["charge", "assign", "close"],
  charged: ["hearing", "suspend", "close"],
  hearing: ["report", "suspend"],
  enquired: ["decide", "suspend", "close"],
};
const MANAGE_ONLY = new Set<Step>(["assign", "suspend", "lift-suspension", "decide", "close"]);
const LABEL: Record<Step, string> = {
  assign: "Assign an officer", charge: "Charge (show-cause notice)", suspend: "Suspend", "lift-suspension": "Lift suspension",
  hearing: "Set the hearing", report: "Enquiry report", decide: "Decide", close: "Close with no action", "appeal-decision": "Decide the appeal",
};
export const OUTCOMES = ["no_action", "warning", "censure", "withheld_increment", "suspension", "demotion", "dismissal"];

const REDECIDE = new Set(["rejected", "expired", "cancelled"]);
export const APPEAL_RESULTS = ["upheld", "reduced", "overturned"];

/** The steps a case's status allows. A suspended case offers "lift" instead of "suspend"; HR executives get only charge, hearing and report.
 *  An appealed case offers only the appeal decision, to those the server says may hear it. A dismissal or demotion whose approval was
 *  rejected, expired or cancelled (and not appealed) can be decided again. The server checks every step again. */
export function caseSteps(c: Pick<CaseFile, "status" | "suspended" | "outcome" | "approval_status" | "appeal_outcome" | "can_hear_appeal">, manage: boolean): Step[] {
  if (c.status === "appealed") return c.can_hear_appeal ? ["appeal-decision"] : [];
  const redo = (c.outcome === "dismissal" || c.outcome === "demotion") && REDECIDE.has(c.approval_status ?? "") && !c.appeal_outcome;
  const steps = c.status === "decided" ? (redo ? ["decide" as Step] : []) : BY_STATUS[c.status] ?? [];
  return steps.map((s) => (s === "suspend" && c.suspended ? "lift-suspension" : s)).filter((s) => manage || !MANAGE_ONLY.has(s));
}

/** The request body for a step, from the form's text values: trimmed, numbers as numbers, only the fields that step takes. */
export function stepBody(step: Step, v: Record<string, string>): Record<string, unknown> {
  const t = (k: string) => (v[k] ?? "").trim();
  const num = (k: string) => (t(k) === "" ? undefined : Number(t(k)));
  switch (step) {
    case "assign": return { officer_code: t("officer_code").toUpperCase() };
    case "charge": return { charge_text: t("charge_text"), reply_days: num("reply_days") };
    case "suspend": return { start: t("start"), days: num("days") };
    case "lift-suspension": return {};
    case "hearing": return { at: t("at"), place: t("place") };
    case "report": return { report_text: t("report_text") };
    case "decide": {
      const o = t("outcome");
      return { outcome: o, note: t("note"), penalty_days: o === "suspension" ? num("penalty_days") : undefined,
        last_working_day: o === "dismissal" ? t("last_working_day") : undefined, hold_months: o === "withheld_increment" ? num("hold_months") : undefined,
        ...(o === "demotion" ? { new_designation: t("new_designation"), new_gross: num("new_gross"), effective_date: t("effective_date") } : {}) };
    }
    case "appeal-decision": return { result: t("result"), note: t("note"), new_outcome: t("result") === "reduced" ? t("new_outcome") : undefined };
    case "close": return { reason: t("reason") };
  }
}

const FLOW: CaseStatus[] = ["reported", "open", "charged", "hearing", "enquired", "decided", "closed"];
const FLOW_LABELS = ["Reported", "Officer assigned", "Charged", "Hearing set", "Enquiry report", "Decided", "Closed"];

/** HR: disciplinary cases from report to decision. Case files are confidential; the assistant has no access to them. */
export default function DisciplinePage({ user }: { user: Me }) {
  const manage = user.permissions.includes("discipline.manage");
  const [status, setStatus] = useState("");
  const [shown, setShown] = useState<number | null>(null);
  const [adding, setAdding] = useState(false);
  const [opened, setOpened] = useState<number | null>(null);
  const tabs: Tab[] = [{ id: "cases", label: "Cases" }, ...(manage ? [{ id: "rules", label: "Rules" }] : [])];
  const [tab, setTab] = useTab(tabs.map((t) => t.id));
  const q = useQuery({ queryKey: ["discipline", "cases"], queryFn: api.disciplineCases });
  const rows = (q.data ?? []).filter((c) => !status || c.status === status);
  if (shown !== null) return <div className="page"><CaseView key={shown} id={shown} manage={manage} onBack={() => setShown(null)} /></div>;
  return (
    <div className="page">
      <PageHeader title="Disciplinary cases" description="Confidential. Open a case file only when you work on it."
        actions={manage && <button className="primary" onClick={() => { setOpened(null); setAdding(true); }}>Open a case</button>} />
      {opened !== null && <p className="ui-callout info" role="status">Case #{opened} opened. <button className="link" onClick={() => setShown(opened)}>Go to the case</button></p>}
      <Tabs tabs={tabs} active={tab} onChange={setTab} label="Discipline sections">
        {tab === "cases" && (
          <>
            <div className="ui-toolbar">
              <label>Status<select value={status} onChange={(e) => setStatus(e.target.value)}>
                <option value="">All</option>{STATUSES.map((s) => <option key={s} value={s}>{humanize(s)}</option>)}</select></label>
            </div>
            {q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p> : rows.length === 0 ? <EmptyState title={status ? `No ${humanize(status).toLowerCase()} cases` : "No cases"} /> : (
              <div className="table-wrap"><table className="grid"><thead><tr><th>Case</th><th>Employee</th><th>Status</th><th>Officer</th><th>Reply due</th><th>Hearing</th><th>Outcome</th><th><span className="sr-only">Actions</span></th></tr></thead>
                <tbody>{rows.map((c) => (
                  <tr key={c.id}>
                    <td><span className="ui-num">#{c.id}</span> <span className="muted">{humanize(c.source)}</span></td>
                    <td>{c.employee_code} <span className="muted">{c.employee_name}</span></td>
                    <td><span className="badges"><Status value={c.status} />{c.suspended && <StatusBadge tone="warn">Suspended</StatusBadge>}</span></td>
                    <td>{c.officer ?? "—"}</td>
                    <td><span className="badges">{c.reply_due_on ?? "—"}{c.replied ? <StatusBadge tone="good">Replied</StatusBadge> : c.reply_overdue && <StatusBadge tone="bad">Overdue</StatusBadge>}</span></td>
                    <td>{when(c.hearing_at) || "—"}</td>
                    <td>{c.outcome ? humanize(c.outcome) : "—"}</td>
                    <td className="actions"><button onClick={() => setShown(c.id)} aria-label={`Open case #${c.id}`}>Open</button></td>
                  </tr>
                ))}</tbody></table></div>
            )}
          </>
        )}
        {tab === "rules" && <PolicyForm />}
      </Tabs>
      {manage && <Drawer open={adding} title="Open a case" onClose={() => setAdding(false)}><OpenCase onOpened={(id) => { setAdding(false); setOpened(id); }} /></Drawer>}
    </div>
  );
}

function CaseView({ id, manage, onBack }: { id: number; manage: boolean; onBack: () => void }) {
  const q = useQuery({ queryKey: ["discipline", "case", id], queryFn: () => api.caseFile(id) });
  const notice = useMutation({ mutationFn: () => api.downloadProtected(api.noticePath(id), `notice-${id}.pdf`) });
  const back = <button className="link ui-back" onClick={onBack}>‹ All cases</button>;
  if (q.isPending) return <>{back}<Loading /></>;
  if (q.isError) return <>{back}<p className="error" role="alert">{errorText(q.error)}</p></>;
  const c = q.data;
  const facts: [string, string | null | undefined][] = [
    ["Status", humanize(c.status)], ["Source", humanize(c.source)], ["Raised by", c.raised_by], ["Opened", c.created_at.slice(0, 10)], ["Officer", c.officer],
    ["Charged", when(c.charged_at)], ["Notice received", when(c.charge_received_at) || (c.charged_at ? "Not signed for yet" : null)],
    ["Reply due", c.reply_due_on], ["Replied", when(c.replied_at) || (c.reply_overdue ? "Overdue" : null)],
    ["Suspended", c.suspended_from ? `${c.suspended_from} to ${c.suspended_until ?? "?"}` : null],
    ["Hearing", c.hearing_at ? `${when(c.hearing_at)}, ${c.hearing_place ?? ""}` : null],
    ["Outcome", c.outcome ? humanize(c.outcome) : null], ["Decided", c.decided_at ? `${when(c.decided_at)} by ${c.decided_by ?? "?"}` : null],
    ["Termination", c.termination_status ? humanize(c.termination_status) : null],
    ["Approval", c.approval_status ? humanize(c.approval_status) : null], ["Pay rises held until", c.increment_withheld_until],
    ["Appeal by", c.appeal_due_on], ["Appealed", when(c.appealed_at)],
    ["Appeal result", c.appeal_outcome ? `${humanize(c.appeal_outcome)}${c.appeal_decided_at ? ` (${when(c.appeal_decided_at)})` : ""}` : null],
  ];
  const texts: [string, string | null | undefined][] = [["Allegation", c.allegation], ["Charge", c.charge_text], ["Reply", c.reply_text],
    ["Enquiry report", c.enquiry_report], ["Decision note", c.outcome_note], ["Appeal grounds", c.appeal_text], ["Appeal decision note", c.appeal_note]];
  return (
    <>
      {back}
      <PageHeader title={<>Case <span className="ui-num">#{c.id}</span>: {c.employee_name}</>}
        meta={<><Status value={c.status} />{c.suspended && <StatusBadge tone="warn">Suspended</StatusBadge>}<span className="ui-num">{c.employee_code}</span><span>{humanize(c.source)}</span></>}
        actions={c.charged_at && <button disabled={notice.isPending} onClick={() => notice.mutate()}>Download the notice</button>} />
      {c.status !== "appealed" && FLOW.includes(c.status) && <Steps steps={FLOW_LABELS} current={c.status === "closed" ? FLOW.length : FLOW.indexOf(c.status) + 1} label="Case progress" />}
      {notice.isError && <p className="error" role="alert">{errorText(notice.error)}</p>}
      <section aria-labelledby="next-title" className="ui-card">
        <h3 id="next-title">Next step</h3>
        <CaseActions c={c} manage={manage} />
      </section>
      <section aria-labelledby="facts-title">
        <h3 id="facts-title">Facts</h3>
        <dl className="facts">{facts.filter(([, v]) => v).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      </section>
      {texts.filter(([, v]) => v).map(([k, v]) => <section key={k}><h3>{k}</h3><pre className="letter">{v}</pre></section>)}
      <section aria-labelledby="timeline-title">
        <h3 id="timeline-title">Timeline</h3>
        <ol className="timeline">{c.events.map((e, i) => <li key={i}><span className="muted ui-num">{when(e.at)}</span><span><strong>{humanize(e.step)}</strong>{e.by && ` by ${e.by}`}{e.note && `: ${e.note}`}</span></li>)}</ol>
      </section>
    </>
  );
}

function CaseActions({ c, manage }: { c: CaseFile; manage: boolean }) {
  const qc = useQueryClient();
  const [open, setOpen] = useState<Step | null>(null);
  const [manual, setManual] = useState<string | null>(null); // something the server could not do itself, e.g. reversing an applied demotion
  const go = useMutation({
    mutationFn: ({ step, body }: { step: Step; body: object }) => api.caseStep(c.id, step, body),
    onSuccess: (r) => { setOpen(null); setManual(r.manual_step ?? null); ["discipline", "approvals"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); },
  });
  const steps = caseSteps(c, manage);
  const todo = manual && <p className="error" role="alert"><strong>Still to do by hand:</strong> {manual}</p>;
  if (steps.length === 0) return todo || <p className="ui-help">Nothing for you to do on this case now.</p>;
  return (
    <>
      {todo}
      <div className="buttons">{steps.map((s) => (
        <button key={s} className={open === s ? "primary" : ""} onClick={() => { go.reset(); setOpen(open === s ? null : s); }}>{LABEL[s]}</button>
      ))}</div>
      {open && <StepForm key={open} step={open} busy={go.isPending} onSend={(body) => go.mutate({ step: open, body })} />}
      {go.isError && <p className="error" role="alert">{errorText(go.error)}</p>}
      {go.isSuccess && !open && <p role="status">Saved.</p>}
    </>
  );
}

function StepForm({ step, busy, onSend }: { step: Step; busy: boolean; onSend: (body: object) => void }) {
  const [v, setV] = useState<Record<string, string>>(step === "decide" ? { outcome: "warning" } : step === "appeal-decision" ? { result: "upheld", new_outcome: "warning" } : step === "suspend" ? { start: isoDay(new Date()) } : {});
  const set = (k: string) => (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => setV({ ...v, [k]: e.target.value });
  const text = (k: string, label: string) => <label className="wide">{label}<textarea required rows={6} minLength={20} maxLength={4000} value={v[k] ?? ""} onChange={set(k)} /></label>;
  const fields: Record<Step, ReactElement> = {
    assign: <label>Officer's employee code<input required pattern="EMP-[0-9]{1,6}" placeholder="EMP-012" value={v.officer_code ?? ""} onChange={set("officer_code")} /></label>,
    charge: <>{text("charge_text", "Charge (the person reads this in the notice)")}
      <label>Days to reply (empty: the policy's)<input type="number" min={7} max={30} value={v.reply_days ?? ""} onChange={set("reply_days")} /></label></>,
    suspend: <><label>From<input required type="date" value={v.start ?? ""} onChange={set("start")} /></label>
      <label>Days<input required type="number" min={1} max={90} value={v.days ?? ""} onChange={set("days")} /></label></>,
    "lift-suspension": <p className="muted wide">The suspension ends now.</p>,
    hearing: <><label>When<input required type="datetime-local" value={v.at ?? ""} onChange={set("at")} /></label>
      <label className="wide">Where<input required minLength={3} maxLength={120} value={v.place ?? ""} onChange={set("place")} /></label></>,
    report: text("report_text", "Enquiry report (only the assigned officer can send it)"),
    decide: <><label>Outcome<select value={v.outcome} onChange={set("outcome")}>{OUTCOMES.map((o) => <option key={o} value={o}>{humanize(o)}</option>)}</select></label>
      {v.outcome === "suspension" && <label>Suspension days<input required type="number" min={1} max={30} value={v.penalty_days ?? ""} onChange={set("penalty_days")} /></label>}
      {v.outcome === "dismissal" && <label>Last working day<input required type="date" value={v.last_working_day ?? ""} onChange={set("last_working_day")} /></label>}
      {v.outcome === "dismissal" && <p className="muted wide">Dismissal opens a termination that another HR manager approves on Approvals.</p>}
      {v.outcome === "withheld_increment" && <label>Hold pay rises for (months)<input required type="number" min={1} max={36} value={v.hold_months ?? ""} onChange={set("hold_months")} /></label>}
      {v.outcome === "demotion" && <>
        <label>New designation (lower, same department)<input required maxLength={100} value={v.new_designation ?? ""} onChange={set("new_designation")} /></label>
        <label>New monthly gross (BDT, not above current pay)<input required type="number" min={1} step={1} value={v.new_gross ?? ""} onChange={set("new_gross")} /></label>
        <label>Effective from (the 1st of a month)<input required type="date" value={v.effective_date ?? ""} onChange={set("effective_date")} /></label>
        <p className="muted wide">Another HR manager approves the demotion on Approvals; it then changes the designation and pay.</p>
      </>}
      {text("note", "Reasons for the decision")}</>,
    close: text("reason", "Why the case closes with no action"),
    "appeal-decision": <><label>Result<select value={v.result} onChange={set("result")}>{APPEAL_RESULTS.map((o) => <option key={o} value={o}>{humanize(o)}</option>)}</select></label>
      {v.result === "reduced" && <label>Lighter outcome<select value={v.new_outcome} onChange={set("new_outcome")}>{["warning", "censure"].map((o) => <option key={o} value={o}>{humanize(o)}</option>)}</select></label>}
      {text("note", "Reasons for the appeal decision")}</>,
  };
  return (
    <form className="form" onSubmit={(e) => { e.preventDefault(); onSend(stepBody(step, v)); }}>
      {fields[step]}
      <div className="buttons wide"><button className="primary" disabled={busy}>{LABEL[step]}</button></div>
    </form>
  );
}

function OpenCase({ onOpened }: { onOpened: (id: number) => void }) {
  const qc = useQueryClient();
  const [code, setCode] = useState("");
  const [text, setText] = useState("");
  const send = useMutation({
    mutationFn: () => api.openCase(code.trim().toUpperCase(), text.trim()),
    onSuccess: (r) => { setCode(""); setText(""); qc.invalidateQueries({ queryKey: ["discipline"] }); onOpened(r.id); },
  });
  return (
    <>
      <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); send.mutate(); }}>
        <label>Employee code<input required pattern="EMP-[0-9]{1,6}" placeholder="EMP-012" value={code} onChange={(e) => setCode(e.target.value)} /></label>
        <label className="wide">Allegation (facts: what, when, where, who saw it)<textarea required rows={6} minLength={20} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)} /></label>
        <div className="buttons wide"><button className="primary" disabled={send.isPending}>Open the case</button></div>
        {send.isError && <p className="error wide">{errorText(send.error)}</p>}
      </form>
    </>
  );
}

const POLICY_FIELDS: [keyof DisciplinePolicy, string, number, number][] = [
  ["reply_days", "Days to reply to a charge (Labour Act minimum 7)", 7, 30],
  ["hearing_notice_days", "Days' notice before a hearing", 1, 30],
  ["suspension_max_days", "Longest suspension during an enquiry (days)", 1, 90],
  ["penalty_suspension_max_days", "Longest suspension as a penalty (days)", 1, 30],
  ["appeal_days", "Days to appeal a decision", 7, 90],
  ["increment_hold_max_months", "Longest hold on pay rises (months)", 1, 36],
];

function PolicyForm() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["discipline", "policy"], queryFn: api.disciplinePolicy });
  const [edit, setEdit] = useState<DisciplinePolicy | null>(null);
  const f = edit ?? q.data;
  const save = useMutation({ mutationFn: api.setDisciplinePolicy, onSuccess: () => { setEdit(null); qc.invalidateQueries({ queryKey: ["discipline", "policy"] }); } });
  return (
    <section aria-labelledby="rules-title">
      <h3 id="rules-title">Rules</h3>
      <p className="ui-callout">The defaults are placeholders until legal confirms them.</p>
      {q.isError && <p className="error">{errorText(q.error)}</p>}
      {f && (
        <form className="form" onSubmit={(e) => { e.preventDefault(); save.mutate(f); }}>
          {POLICY_FIELDS.map(([k, label, min, max]) => (
            <label key={k}>{label}<input required type="number" min={min} max={max} value={f[k]} onChange={(e) => setEdit({ ...f, [k]: Number(e.target.value) })} /></label>
          ))}
          <div className="buttons wide"><button className="primary" disabled={save.isPending || !edit}>Save</button></div>
          {save.isError && <p className="error wide">{errorText(save.error)}</p>}
          {save.isSuccess && <p className="wide" role="status">Saved.</p>}
        </form>
      )}
    </section>
  );
}
