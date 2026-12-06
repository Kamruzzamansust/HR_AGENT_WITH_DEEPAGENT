import { useMutation, useQuery, useQueryClient, type UseQueryResult } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize, isoDay } from "../format";
import type { LeaveCheck, LeaveIn, Me } from "../types";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import { Status } from "../components/ui/StatusBadge";
import Drawer from "../components/ui/Drawer";
import StatCard from "../components/ui/StatCard";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

export const TYPES = ["annual", "casual", "sick", "maternity", "paternity", "unpaid", "compensatory"];
const HALF_DAY_TYPES = ["annual", "casual", "sick"];

export default function LeavePage({ user }: { user: Me }) {
  const qc = useQueryClient();
  const balances = useQuery({ queryKey: ["leave", "balances"], queryFn: api.leaveBalances });
  const requests = useQuery({ queryKey: ["leave", "requests"], queryFn: api.leaveRequests });
  const credits = useQuery({ queryKey: ["leave", "credits"], queryFn: api.myCredits });
  const refresh = () => { qc.invalidateQueries({ queryKey: ["leave"] }); qc.invalidateQueries({ queryKey: ["approvals"] }); qc.invalidateQueries({ queryKey: ["dashboard"] }); };
  const cancel = useMutation({ mutationFn: api.cancelLeave, onSuccess: refresh });
  const [drawer, setDrawer] = useState<"" | "apply" | "comp">("");
  const [sent, setSent] = useState("");
  const tabs: Tab[] = [{ id: "requests", label: "My requests" }, { id: "comp", label: "Compensatory days" },
    ...(user.permissions.includes("leave.read_team") ? [{ id: "team", label: "Who is away" }] : [])];
  const [tab, setTab] = useTab(tabs.map((t) => t.id));
  const done = (msg: string, to: string) => { setDrawer(""); setSent(msg); setTab(to); refresh(); };

  return (
    <div className="page">
      <PageHeader title="Leave" description="Check your balance, apply for leave and follow your requests."
        actions={<>
          {credits.data?.offered && <button onClick={() => { setSent(""); setDrawer("comp"); }}>Ask for a compensatory day</button>}
          <button className="primary" onClick={() => { setSent(""); setDrawer("apply"); }}>Apply for leave</button>
        </>} />
      {sent && <p className="ui-callout info" role="status">{sent}</p>}
      <section aria-labelledby="bal-title">
        <h3 id="bal-title">Balance {balances.data?.[0] ? <span className="ui-num">{balances.data[0].year}</span> : ""}</h3>
        {balances.isPending ? <Loading lines={2} /> : balances.isError ? <p className="error" role="alert">{errorText(balances.error)}</p> : (
          <ul className="ui-stats plain-list">
            {balances.data.map((b) => (
              <li key={b.leave_type}>
                <StatCard label={humanize(b.leave_type)} value={<>{b.available} <small className="ui-stat-unit">days left</small></>}
                  hint={<span className="ui-num">{b.entitled} a year, {b.used} used{Number(b.pending_or_upcoming) > 0 ? `, ${b.pending_or_upcoming} pending or upcoming` : ""}</span>} />
              </li>
            ))}
          </ul>
        )}
      </section>
      <Tabs tabs={tabs} active={tab} onChange={setTab} label="Leave sections">
        {tab === "requests" && (
          <>
            {cancel.isError && <p className="error" role="alert">{errorText(cancel.error)}</p>}
            {cancel.data && !cancel.data.cancelled && <p className="error" role="alert">{cancel.data.reason}</p>}
            {requests.isPending ? <Loading /> : requests.isError ? <p className="error" role="alert">{errorText(requests.error)}</p> : requests.data.length === 0
              ? <EmptyState title="No leave requests yet" action={<button className="primary" onClick={() => setDrawer("apply")}>Apply for leave</button>} /> : (
              <div className="table-wrap"><table className="grid">
                <thead><tr><th>Type</th><th>From</th><th>To</th><th className="num">Days</th><th>Status</th><th><span className="sr-only">Actions</span></th></tr></thead>
                <tbody>{requests.data.map((r) => (
                  <tr key={r.id}>
                    <td>{humanize(r.leave_type)}{r.half_day ? " (half day)" : ""}</td><td>{r.start_date}</td><td>{r.end_date}</td><td className="num">{r.days}</td><td><Status value={r.status} /></td>
                    <td className="actions">{r.status === "pending" && <button disabled={cancel.isPending} onClick={() => cancel.mutate(r.id)}>Withdraw</button>}</td>
                  </tr>
                ))}</tbody>
              </table></div>
            )}
          </>
        )}
        {tab === "comp" && <CompCredits q={credits} onAsk={() => setDrawer("comp")} />}
        {tab === "team" && <TeamCalendar />}
      </Tabs>
      <Drawer open={drawer === "apply"} title="Apply for leave" onClose={() => setDrawer("")}>
        <ApplyForm onSubmitted={() => done("Request sent for approval. You can follow it under My requests.", "requests")} />
      </Drawer>
      <Drawer open={drawer === "comp"} title="Ask for a compensatory day" onClose={() => setDrawer("")}>
        {credits.data && <CompForm d={credits.data} onSent={(m) => done(m, "comp")} />}
      </Drawer>
    </div>
  );
}

const exceptions = (c: LeaveCheck) => (Array.isArray(c.exception_reasons) ? (c.exception_reasons as string[]) : []);

function ApplyForm({ onSubmitted }: { onSubmitted: () => void }) {
  const [form, setForm] = useState<LeaveIn>({ leave_type: "annual", start_date: "", end_date: "", reason: "" });
  const [checked, setChecked] = useState<LeaveCheck | null>(null);
  const [done, setDone] = useState("");
  const set = (k: keyof LeaveIn, v: string | boolean) => {
    // a reason typed before switching to sick leave is dropped: health details are not sent; a half day is one day of a paid type
    setForm((f) => {
      const n = { ...f, [k]: v, ...(k === "leave_type" && v === "sick" ? { reason: "" } : {}) };
      if (!HALF_DAY_TYPES.includes(n.leave_type)) n.half_day = false;
      return n.half_day ? { ...n, end_date: n.start_date } : n;
    });
    setChecked(null); setDone("");
  };
  const check = useMutation({ mutationFn: api.checkLeave, onSuccess: setChecked });
  const submit = useMutation({
    mutationFn: api.submitLeave,
    onSuccess: (r) => {
      if (r.submitted) { setDone("Request sent for approval."); setChecked(null); setForm((f) => ({ ...f, start_date: "", end_date: "", reason: "" })); onSubmitted(); }
      else setChecked({ ...r, ok: false, errors: r.errors ?? ["The request was not accepted."], warnings: r.warnings ?? [] });
    },
  });
  const ready = form.start_date && form.end_date;

  return (
    <>
      <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); if (ready) check.mutate(form); }}>
        <label>Type
          <select value={form.leave_type} onChange={(e) => set("leave_type", e.target.value)}>
            {TYPES.map((t) => <option key={t} value={t}>{humanize(t)}</option>)}
          </select>
        </label>
        <label>From<input type="date" required value={form.start_date} min={isoDay(new Date())} onChange={(e) => set("start_date", e.target.value)} /></label>
        {!form.half_day && <label>To<input type="date" required value={form.end_date} min={form.start_date || undefined} onChange={(e) => set("end_date", e.target.value)} /></label>}
        {HALF_DAY_TYPES.includes(form.leave_type) && (
          <label className="check"><input type="checkbox" checked={!!form.half_day} onChange={(e) => set("half_day", e.target.checked)} /> Half day (one day, 0.5 deducted)</label>
        )}
        {form.leave_type !== "sick" && (
          <label className="wide">Reason (optional)<input maxLength={200} value={form.reason} onChange={(e) => set("reason", e.target.value)} /></label>
        )}
        {form.leave_type === "sick" && <p className="muted wide">No reason is asked for sick leave: health details are not stored.</p>}
        <div className="wide buttons">
          <button type="submit" disabled={!ready || check.isPending}>Check</button>
          <button type="button" className="primary" disabled={!checked?.ok || submit.isPending} onClick={() => submit.mutate(form)}>Send for approval</button>
        </div>
      </form>
      {(check.isError || submit.isError) && <p className="error">{errorText(check.error ?? submit.error)}</p>}
      {checked && (
        <div className={checked.ok ? "result ok" : "result bad"} role="status">
          {checked.ok ? <p>Allowed: {String(checked.days ?? "")} day(s){checked.approver ? `, approved by ${String(checked.approver)}` : ""}.</p> : <p>Not allowed:</p>}
          {checked.errors.length > 0 && <ul>{checked.errors.map((m) => <li key={m}>{m}</li>)}</ul>}
          {exceptions(checked).length > 0 && (
            <><p>This needs the HR manager's approval because:</p><ul>{exceptions(checked).map((m) => <li key={m}>{m}</li>)}</ul></>
          )}
          {checked.warnings.length > 0 && <ul className="muted">{checked.warnings.map((m) => <li key={m}>{m}</li>)}</ul>}
        </div>
      )}
      {done && <p role="status">{done}</p>}
    </>
  );
}

function TeamCalendar() {
  const start = isoDay(new Date());
  const end = isoDay(new Date(Date.now() + 30 * 86_400_000));
  const q = useQuery({ queryKey: ["leave", "calendar", start], queryFn: () => api.teamCalendar(start, end) });
  return (
    <section aria-labelledby="away-title">
      <h3 id="away-title">Who is away in the next 30 days</h3>
      {q.isPending ? <Loading /> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <EmptyState title="Nobody in your team is away in the next 30 days" /> : (
        <div className="table-wrap"><table className="grid">
          <thead><tr><th>Person</th><th>From</th><th>To</th><th>Status</th></tr></thead>
          <tbody>{q.data.map((a) => (
            <tr key={`${a.employee_code}-${a.start_date}`}><td>{a.employee_name} <span className="muted">{a.employee_code}</span></td><td>{a.start_date}</td><td>{a.end_date}</td><td><Status value={a.status} /></td></tr>
          ))}</tbody>
        </table></div>
      )}
    </section>
  );
}

type Credits = Awaited<ReturnType<typeof api.myCredits>>;

/** Worked on a weekly holiday, public holiday or rostered day off: ask for a compensatory leave day (the line manager approves). */
function CompForm({ d, onSent }: { d: Credits; onSent: (msg: string) => void }) {
  const [f, setF] = useState({ work_date: "", note: "" });
  const go = useMutation({
    mutationFn: () => api.claimCompDay({ work_date: f.work_date, note: f.note.trim() || undefined }),
    onSuccess: (r) => { setF({ work_date: "", note: "" }); onSent(`Sent to your ${r.approver}. If approved, use it by ${r.expires_on}.`); },
  });
  return (
    <>
      <p className="ui-help">Worked on a weekly holiday, a public holiday or a rostered day off? Ask for a leave day instead of overtime pay.
        You need at least {Math.round((d.min_worked_minutes ?? 0) / 6) / 10} hours in attendance that day; the day lapses {d.expires_after_days} days after it was worked.</p>
      <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
        <label>Day worked<input type="date" required max={isoDay(new Date())} value={f.work_date} onChange={(e) => { go.reset(); setF({ ...f, work_date: e.target.value }); }} /></label>
        <label className="wide">Note (optional)<input maxLength={200} value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} /></label>
        <div className="wide buttons"><button className="primary" disabled={go.isPending}>Ask for a compensatory day</button></div>
        {go.isError && <p className="error wide" role="alert">{errorText(go.error)}</p>}
      </form>
    </>
  );
}

function CompCredits({ q, onAsk }: { q: UseQueryResult<Credits>; onAsk: () => void }) {
  if (q.isPending) return <Loading />;
  if (q.isError) return <p className="error" role="alert">{errorText(q.error)}</p>;
  const d = q.data;
  if (!d.offered && d.credits.length === 0) return <EmptyState title="The company does not offer compensatory leave" />;
  if (d.credits.length === 0) return <EmptyState title="No compensatory days yet" action={<button onClick={onAsk}>Ask for a compensatory day</button>}>Worked on a day off? Ask for a leave day instead of overtime pay.</EmptyState>;
  return (
    <div className="table-wrap"><table className="grid"><thead><tr><th>For</th><th>Type</th><th className="num">Days</th><th>Status</th><th>Use by</th><th className="num">Left</th></tr></thead>
      <tbody>{d.credits.map((c) => (
        <tr key={c.id}><td>{c.work_date ? `Worked ${c.work_date}` : c.reason}</td><td>{humanize(c.leave_type)}</td><td className="num">{c.days}</td><td><Status value={c.status} /></td>
          <td>{c.expires_on ?? (c.year ? `${c.year}` : "")}</td><td className="num">{c.days_left ?? ""}</td></tr>))}</tbody></table></div>
  );
}
