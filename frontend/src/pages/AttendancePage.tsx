import { useMutation, useQuery, useQueryClient, type UseQueryResult } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, isoDay } from "../format";
import { weekStart } from "./RostersPage";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatCard from "../components/ui/StatCard";
import StatusBadge, { Status } from "../components/ui/StatusBadge";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

const hours = (minutes: number) => `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
const TABS: Tab[] = [{ id: "month", label: "Month" }, { id: "home", label: "Home office" }, { id: "shifts", label: "My shifts" }];

type HomeOfficeData = Awaited<ReturnType<typeof api.myHomeOffice>>;

export default function AttendancePage() {
  const [month, setMonth] = useState(isoDay(new Date()).slice(0, 7));
  const q = useQuery({ queryKey: ["attendance", month], queryFn: () => api.attendanceMonth(month) });
  const home = useQuery({ queryKey: ["home-office"], queryFn: api.myHomeOffice });
  const [tab, setTab] = useTab(TABS.map((t) => t.id));
  const [asking, setAsking] = useState(false);
  const [sent, setSent] = useState("");

  return (
    <div className="page">
      <PageHeader title="Attendance" description="Your attendance by month, home office requests and this week's shifts."
        actions={home.data?.enabled && <button className="primary" onClick={() => { setSent(""); setAsking(true); }}>Ask for home office</button>} />
      {sent && <p className="ui-callout info" role="status">{sent}</p>}
      <Tabs tabs={TABS} active={tab} onChange={setTab} label="Attendance sections">
        {tab === "month" && (
          <>
            <div className="ui-toolbar">
              <label>Month<input type="month" value={month} max={isoDay(new Date()).slice(0, 7)} onChange={(e) => e.target.value && setMonth(e.target.value)} /></label>
            </div>
            {q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p> : (
              <>
                <ul className="ui-stats plain-list">
                  <li><StatCard label="Days recorded" value={<span className="ui-num">{q.data.days_recorded}</span>} /></li>
                  <li><StatCard label="Worked" value={<span className="ui-num">{hours(q.data.worked_minutes)}</span>} /></li>
                  <li><StatCard label="Overtime" value={<span className="ui-num">{hours(q.data.overtime_minutes)}</span>} /></li>
                </ul>
                {q.data.late_dates.length > 0 && <p className="ui-callout"><strong>Late:</strong> <span className="ui-num">{q.data.late_dates.join(", ")}</span></p>}
                {q.data.missing_checkout_dates.length > 0 && <p className="ui-callout"><strong>Missing check-out:</strong> <span className="ui-num">{q.data.missing_checkout_dates.join(", ")}</span></p>}
                <section aria-labelledby="by-status-title">
                  <h3 id="by-status-title">Days by status</h3>
                  {Object.keys(q.data.by_status).length === 0 ? <EmptyState title="No attendance recorded this month" /> : (
                    <div className="table-wrap"><table className="grid">
                      <thead><tr><th>Status</th><th className="num">Days</th></tr></thead>
                      <tbody>{Object.entries(q.data.by_status).map(([k, v]) => <tr key={k}><td><Status value={k} /></td><td className="num">{v}</td></tr>)}</tbody>
                    </table></div>
                  )}
                </section>
                <p className="ui-help">{q.data.note}</p>
              </>
            )}
          </>
        )}
        {tab === "home" && <HomeOffice q={home} onAsk={() => { setSent(""); setAsking(true); }} />}
        {tab === "shifts" && <MyWeek />}
      </Tabs>
      {home.data?.enabled && (
        <Drawer open={asking} title="Ask for home office" onClose={() => setAsking(false)}>
          <AskHomeOffice d={home.data} onSent={(msg) => { setAsking(false); setSent(msg); setTab("home"); }} />
        </Drawer>
      )}
    </div>
  );
}

function MyWeek() {
  const start = weekStart(new Date());
  const q = useQuery({ queryKey: ["rosters", "me", start], queryFn: () => api.myRoster(start) });
  return (
    <section aria-labelledby="week-title">
      <h3 id="week-title">My shifts this week</h3>
      {q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Day</th><th>Shift</th></tr></thead>
          <tbody>{q.data.days.map((d) => (
            <tr key={d.date}><td className="ui-num">{new Date(`${d.date}T00:00`).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" })}</td>
              <td>{d.day_off ? <StatusBadge>Day off</StatusBadge> : d.shift ? <>{d.shift} <span className="ui-num">{d.start}–{d.end}</span></> : <span className="muted">No shift set</span>}</td></tr>))}</tbody></table></div>
      )}
    </section>
  );
}

function AskHomeOffice({ d, onSent }: { d: HomeOfficeData; onSent: (msg: string) => void }) {
  const qc = useQueryClient();
  const [f, setF] = useState({ start_date: "", end_date: "", reason: "" });
  const go = useMutation({
    mutationFn: () => api.askHomeOffice({ ...f, end_date: f.end_date || f.start_date, reason: f.reason.trim() }),
    onSuccess: (r) => { setF({ start_date: "", end_date: "", reason: "" }); qc.invalidateQueries({ queryKey: ["home-office"] }); onSent(`${r.days} work day(s) sent to your ${r.approver}.`); },
  });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
      <p className="ui-help wide">Ask in advance; your line manager approves. At most {d.max_days_per_month} work day(s) a month ({d.used_this_month} asked or approved this month).
        An approved day counts as a full present day, with no overtime.</p>
      <label>From<input type="date" required min={isoDay(new Date())} value={f.start_date} onChange={(e) => { go.reset(); setF({ ...f, start_date: e.target.value }); }} /></label>
      <label>To<input type="date" min={f.start_date || isoDay(new Date())} value={f.end_date} onChange={(e) => setF({ ...f, end_date: e.target.value })} /></label>
      <label className="wide">Reason (optional)<input maxLength={200} value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} /></label>
      <div className="buttons wide"><button className="primary" disabled={go.isPending}>Ask for home office</button></div>
      {go.isError && <p className="error wide" role="alert">{errorText(go.error)}</p>}
    </form>
  );
}

function HomeOffice({ q, onAsk }: { q: UseQueryResult<HomeOfficeData>; onAsk: () => void }) {
  const qc = useQueryClient();
  const cancel = useMutation({ mutationFn: api.cancelHomeOffice, onSuccess: () => qc.invalidateQueries({ queryKey: ["home-office"] }) });
  if (q.isPending) return <Loading />;
  if (q.isError) return <p className="error" role="alert">{errorText(q.error)}</p>;
  const d = q.data;
  return (
    <section aria-labelledby="home-title">
      <h3 id="home-title">Home office</h3>
      {d.enabled ? <p className="ui-help">At most {d.max_days_per_month} work day(s) a month; <span className="ui-num">{d.used_this_month}</span> asked or approved this month.</p>
        : <p className="ui-callout">The company does not offer home office.</p>}
      {cancel.isError && <p className="error" role="alert">{errorText(cancel.error)}</p>}
      {d.requests.length === 0 ? (d.enabled && <EmptyState title="No home office requests yet" action={<button onClick={onAsk}>Ask for home office</button>} />) : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>From</th><th>To</th><th className="num">Work days</th><th>Reason</th><th>Status</th><th><span className="sr-only">Actions</span></th></tr></thead>
          <tbody>{d.requests.map((r) => (
            <tr key={r.id}><td className="ui-num">{r.start_date}</td><td className="ui-num">{r.end_date}</td><td className="num">{r.days}</td><td>{r.reason}</td><td><Status value={r.status} /></td>
              <td className="actions">{r.status === "pending" && <button disabled={cancel.isPending} onClick={() => cancel.mutate(r.id)} aria-label={`Withdraw the request from ${r.start_date}`}>Withdraw</button>}</td></tr>))}</tbody></table></div>
      )}
    </section>
  );
}
