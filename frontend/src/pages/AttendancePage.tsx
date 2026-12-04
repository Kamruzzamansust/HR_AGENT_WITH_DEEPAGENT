import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize, isoDay } from "../format";
import { weekStart } from "./RostersPage";

const hours = (minutes: number) => `${Math.floor(minutes / 60)} h ${minutes % 60} min`;

export default function AttendancePage() {
  const [month, setMonth] = useState(isoDay(new Date()).slice(0, 7));
  const q = useQuery({ queryKey: ["attendance", month], queryFn: () => api.attendanceMonth(month) });

  return (
    <div className="page">
      <h2>Attendance</h2>
      <label className="inline">Month<input type="month" value={month} max={isoDay(new Date()).slice(0, 7)} onChange={(e) => e.target.value && setMonth(e.target.value)} /></label>
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : (
        <>
          <ul className="cards">
            <li className="card"><span className="card-value">{q.data.days_recorded}</span><span>Days recorded</span></li>
            <li className="card"><span className="card-value">{hours(q.data.worked_minutes)}</span><span>Worked</span></li>
            <li className="card"><span className="card-value">{hours(q.data.overtime_minutes)}</span><span>Overtime</span></li>
          </ul>
          <table className="grid">
            <thead><tr><th>Status</th><th>Days</th></tr></thead>
            <tbody>{Object.entries(q.data.by_status).map(([k, v]) => <tr key={k}><td>{humanize(k)}</td><td>{v}</td></tr>)}</tbody>
          </table>
          {q.data.late_dates.length > 0 && <p>Late: {q.data.late_dates.join(", ")}</p>}
          {q.data.missing_checkout_dates.length > 0 && <p>Missing check-out: {q.data.missing_checkout_dates.join(", ")}</p>}
          <p className="muted">{q.data.note}</p>
        </>
      )}
      <HomeOffice />
      <MyWeek />
    </div>
  );
}

function MyWeek() {
  const start = weekStart(new Date());
  const q = useQuery({ queryKey: ["rosters", "me", start], queryFn: () => api.myRoster(start) });
  return (
    <section>
      <h3>My shifts this week</h3>
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : (
        <table className="grid"><thead><tr><th>Day</th><th>Shift</th></tr></thead>
          <tbody>{q.data.days.map((d) => (
            <tr key={d.date}><td>{new Date(`${d.date}T00:00`).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" })}</td>
              <td>{d.day_off ? "Day off" : d.shift ? `${d.shift} ${d.start}–${d.end}` : "No shift set"}</td></tr>))}</tbody></table>
      )}
    </section>
  );
}

function HomeOffice() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["home-office"], queryFn: api.myHomeOffice });
  const [f, setF] = useState({ start_date: "", end_date: "", reason: "" });
  const refresh = () => qc.invalidateQueries({ queryKey: ["home-office"] });
  const go = useMutation({
    mutationFn: () => api.askHomeOffice({ ...f, end_date: f.end_date || f.start_date, reason: f.reason.trim() }),
    onSuccess: () => { setF({ start_date: "", end_date: "", reason: "" }); refresh(); },
  });
  const cancel = useMutation({ mutationFn: api.cancelHomeOffice, onSuccess: refresh });
  if (q.isPending) return null;
  if (q.isError) return <p className="error">{errorText(q.error)}</p>;
  const d = q.data;
  return (
    <section>
      <h3>Home office</h3>
      {d.enabled ? (
        <>
          <p className="muted">Ask in advance; your line manager approves. At most {d.max_days_per_month} work day(s) a month ({d.used_this_month} asked or approved this month).
            An approved day counts as a full present day, with no overtime.</p>
          <form className="form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
            <label>From<input type="date" required min={isoDay(new Date())} value={f.start_date} onChange={(e) => { go.reset(); setF({ ...f, start_date: e.target.value }); }} /></label>
            <label>To<input type="date" min={f.start_date || isoDay(new Date())} value={f.end_date} onChange={(e) => setF({ ...f, end_date: e.target.value })} /></label>
            <label className="wide">Reason (optional)<input maxLength={200} value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} /></label>
            <div className="buttons"><button className="primary" disabled={go.isPending}>Ask for home office</button></div>
            {go.isError && <p className="error wide">{errorText(go.error)}</p>}
            {go.isSuccess && <p className="wide" role="status">{go.data.days} work day(s) sent to your {go.data.approver}.</p>}
          </form>
        </>
      ) : <p className="muted">The company does not offer home office.</p>}
      {cancel.isError && <p className="error">{errorText(cancel.error)}</p>}
      {d.requests.length > 0 && (
        <table className="grid"><thead><tr><th>From</th><th>To</th><th>Work days</th><th>Reason</th><th>Status</th><th></th></tr></thead>
          <tbody>{d.requests.map((r) => (
            <tr key={r.id}><td>{r.start_date}</td><td>{r.end_date}</td><td>{r.days}</td><td>{r.reason}</td><td>{humanize(r.status)}</td>
              <td>{r.status === "pending" && <button disabled={cancel.isPending} onClick={() => cancel.mutate(r.id)}>Cancel</button>}</td></tr>))}</tbody></table>
      )}
    </section>
  );
}
