import { useQuery } from "@tanstack/react-query";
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
