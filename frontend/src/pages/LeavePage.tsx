import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize, isoDay } from "../format";
import type { LeaveCheck, LeaveIn, Me } from "../types";

export const TYPES = ["annual", "casual", "sick", "maternity", "paternity", "unpaid", "compensatory"];
const HALF_DAY_TYPES = ["annual", "casual", "sick"];

export default function LeavePage({ user }: { user: Me }) {
  const qc = useQueryClient();
  const balances = useQuery({ queryKey: ["leave", "balances"], queryFn: api.leaveBalances });
  const requests = useQuery({ queryKey: ["leave", "requests"], queryFn: api.leaveRequests });
  const refresh = () => { qc.invalidateQueries({ queryKey: ["leave"] }); qc.invalidateQueries({ queryKey: ["approvals"] }); qc.invalidateQueries({ queryKey: ["dashboard"] }); };
  const cancel = useMutation({ mutationFn: api.cancelLeave, onSuccess: refresh });

  return (
    <div className="page">
      <h2>Leave</h2>
      <section>
        <h3>Balances {balances.data?.[0] ? balances.data[0].year : ""}</h3>
        {balances.isPending ? <p className="muted">Loading…</p> : balances.isError ? <p className="error">{errorText(balances.error)}</p> : (
          <table className="grid">
            <thead><tr><th>Type</th><th>Entitled</th><th>Used</th><th>Pending or upcoming</th><th>Available</th></tr></thead>
            <tbody>{balances.data.map((b) => (
              <tr key={b.leave_type}><td>{humanize(b.leave_type)}</td><td>{b.entitled}</td><td>{b.used}</td><td>{b.pending_or_upcoming}</td><td><strong>{b.available}</strong></td></tr>
            ))}</tbody>
          </table>
        )}
      </section>
      <ApplyForm onSubmitted={refresh} />
      <CompDays onSent={refresh} />
      <section>
        <h3>My requests</h3>
        {cancel.isError && <p className="error">{errorText(cancel.error)}</p>}
        {cancel.data && !cancel.data.cancelled && <p className="error">{cancel.data.reason}</p>}
        {requests.isPending ? <p className="muted">Loading…</p> : requests.isError ? <p className="error">{errorText(requests.error)}</p> : requests.data.length === 0 ? <p className="muted">No requests yet.</p> : (
          <table className="grid">
            <thead><tr><th>Type</th><th>From</th><th>To</th><th>Days</th><th>Status</th><th></th></tr></thead>
            <tbody>{requests.data.map((r) => (
              <tr key={r.id}>
                <td>{humanize(r.leave_type)}{r.half_day ? " (half day)" : ""}</td><td>{r.start_date}</td><td>{r.end_date}</td><td>{r.days}</td><td>{humanize(r.status)}</td>
                <td>{r.status === "pending" && <button disabled={cancel.isPending} onClick={() => cancel.mutate(r.id)}>Withdraw</button>}</td>
              </tr>
            ))}</tbody>
          </table>
        )}
      </section>
      {user.permissions.includes("leave.read_team") && <TeamCalendar />}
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
    <section>
      <h3>Apply for leave</h3>
      <form className="form" onSubmit={(e) => { e.preventDefault(); if (ready) check.mutate(form); }}>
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
    </section>
  );
}

function TeamCalendar() {
  const start = isoDay(new Date());
  const end = isoDay(new Date(Date.now() + 30 * 86_400_000));
  const q = useQuery({ queryKey: ["leave", "calendar", start], queryFn: () => api.teamCalendar(start, end) });
  return (
    <section>
      <h3>Who is away in the next 30 days</h3>
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <p className="muted">Nobody.</p> : (
        <table className="grid">
          <thead><tr><th>Person</th><th>From</th><th>To</th><th>Status</th></tr></thead>
          <tbody>{q.data.map((a) => (
            <tr key={`${a.employee_code}-${a.start_date}`}><td>{a.employee_name} <span className="muted">{a.employee_code}</span></td><td>{a.start_date}</td><td>{a.end_date}</td><td>{humanize(a.status)}</td></tr>
          ))}</tbody>
        </table>
      )}
    </section>
  );
}

/** Worked on a weekly holiday, public holiday or rostered day off: ask for a compensatory leave day (the line manager approves). */
function CompDays({ onSent }: { onSent: () => void }) {
  const q = useQuery({ queryKey: ["leave", "credits"], queryFn: api.myCredits });
  const [f, setF] = useState({ work_date: "", note: "" });
  const go = useMutation({
    mutationFn: () => api.claimCompDay({ work_date: f.work_date, note: f.note.trim() || undefined }),
    onSuccess: () => { setF({ work_date: "", note: "" }); onSent(); },
  });
  if (q.isPending) return null;
  if (q.isError) return <p className="error">{errorText(q.error)}</p>;
  const d = q.data;
  return (
    <section>
      <h3>Compensatory days</h3>
      {d.offered ? (
        <>
          <p className="muted">Worked on a weekly holiday, a public holiday or a rostered day off? Ask for a leave day instead of overtime pay.
            You need at least {Math.round((d.min_worked_minutes ?? 0) / 6) / 10} hours in attendance that day; the day lapses {d.expires_after_days} days after it was worked.</p>
          <form className="form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
            <label>Day worked<input type="date" required max={isoDay(new Date())} value={f.work_date} onChange={(e) => { go.reset(); setF({ ...f, work_date: e.target.value }); }} /></label>
            <label className="wide">Note (optional)<input maxLength={200} value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} /></label>
            <div className="buttons"><button className="primary" disabled={go.isPending}>Ask for a compensatory day</button></div>
            {go.isError && <p className="error wide">{errorText(go.error)}</p>}
            {go.isSuccess && <p className="wide" role="status">Sent to your {go.data.approver}. If approved, use it by {go.data.expires_on}.</p>}
          </form>
        </>
      ) : <p className="muted">The company does not offer compensatory leave.</p>}
      {d.credits.length > 0 && (
        <table className="grid"><thead><tr><th>For</th><th>Type</th><th>Days</th><th>Status</th><th>Use by</th><th>Left</th></tr></thead>
          <tbody>{d.credits.map((c) => (
            <tr key={c.id}><td>{c.work_date ? `Worked ${c.work_date}` : c.reason}</td><td>{humanize(c.leave_type)}</td><td>{c.days}</td><td>{humanize(c.status)}</td>
              <td>{c.expires_on ?? (c.year ? `${c.year}` : "")}</td><td>{c.days_left ?? ""}</td></tr>))}</tbody></table>
      )}
    </section>
  );
}
