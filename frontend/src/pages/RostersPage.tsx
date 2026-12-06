import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, isoDay } from "../format";
import type { Me, RosterDay, RosterEntry } from "../types";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge from "../components/ui/StatusBadge";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

const hours = (m: number) => `${Math.floor(m / 60)} h ${m % 60} min`;

/** Sunday of the week that holds `d` (the Bangladesh work week runs Sunday to Thursday), as YYYY-MM-DD. */
export function weekStart(d: Date): string {
  const x = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  x.setDate(x.getDate() - x.getDay());
  return isoDay(x);
}
const shiftDays = (day: string, n: number) => { const [y, m, d] = day.split("-").map(Number); return isoDay(new Date(y, m - 1, d + n)); };
/** A cell's value in the select: "" = the default shift, "off" = day off, else a shift id. */
const cellValue = (d: RosterDay) => (d.day_off ? "off" : d.rostered && d.shift_id ? String(d.shift_id) : "");

const TABS: Tab[] = [{ id: "week", label: "Weekly roster" }, { id: "overtime", label: "Overtime" }];

/** Weekly rosters and overtime approval. HR sets anyone's roster (filter by department); a line manager sets their direct reports'. */
export default function RostersPage({ user }: { user: Me }) {
  const hr = user.permissions.includes("roster.manage");
  const [tab, setTab] = useTab(TABS.map((t) => t.id));
  return (
    <div className="page">
      <PageHeader title="Rosters and overtime" description={hr ? "Set anyone's weekly shifts and approve overtime." : "Set your direct reports' weekly shifts and approve their overtime."} />
      <Tabs tabs={TABS} active={tab} onChange={setTab} label="Roster sections">
        {tab === "week" && <Week hr={hr} />}
        {tab === "overtime" && <Overtime self={user.employee_code} />}
      </Tabs>
    </div>
  );
}

function Week({ hr }: { hr: boolean }) {
  const qc = useQueryClient();
  const [start, setStart] = useState(weekStart(new Date()));
  const [dept, setDept] = useState("");
  const [edits, setEdits] = useState<Record<string, string>>({});
  const q = useQuery({ queryKey: ["rosters", start, dept], queryFn: () => api.rosterWeek(start, dept || undefined) });
  const lists = useQuery({ queryKey: ["masterdata"], queryFn: api.masterData, enabled: hr });
  const save = useMutation({
    mutationFn: () => api.saveRoster(Object.entries(edits).map(([k, v]): RosterEntry => {
      const [employee_code, work_date] = k.split("|");
      return { employee_code, work_date, shift_id: v && v !== "off" ? Number(v) : null, day_off: v === "off" };
    })),
    onSuccess: () => { setEdits({}); qc.invalidateQueries({ queryKey: ["rosters"] }); },
  });
  const go = (s: string) => { setEdits({}); save.reset(); setStart(s); };
  const w = q.data;
  const closed = (day: string) => !!w?.closed_months.includes(day.slice(0, 7));
  return (
    <section aria-labelledby="week-title">
      <h3 id="week-title">Week of <span className="ui-num">{start}</span></h3>
      <div className="ui-toolbar">
        {hr && (
          <label>Department<select value={dept} onChange={(e) => { setEdits({}); save.reset(); setDept(e.target.value); }}>
            <option value="">Everyone</option>
            {lists.data?.departments.map((d) => <option key={d.code} value={d.code}>{d.name}</option>)}</select></label>
        )}
        <button onClick={() => go(shiftDays(start, -7))}>Previous week</button>
        <button onClick={() => go(weekStart(new Date()))}>This week</button>
        <button onClick={() => go(shiftDays(start, 7))}>Next week</button>
      </div>
      {q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p> : w && (
        w.people.length === 0 ? <EmptyState title="Nobody to roster here" /> : (
          <form onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
              <div className="table-wrap"><table className="grid roster">
                <thead><tr><th>Employee</th>{w.dates.map((d) => <th key={d}>{new Date(`${d}T00:00`).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" })}</th>)}</tr></thead>
                <tbody>{w.people.map((p) => (
                  <tr key={p.employee_code}>
                    <td>{p.employee_code} <span className="muted">{p.employee_name}</span></td>
                    {p.days.map((d) => {
                      const k = `${p.employee_code}|${d.date}`;
                      const value = edits[k] ?? cellValue(d);
                      const def = d.rostered ? "Default shift" : `Default (${d.shift ?? "none"})`;
                      return (
                        <td key={d.date}>
                          <select aria-label={`${p.employee_name}, ${d.date}`} disabled={closed(d.date)} value={value}
                            onChange={(e) => setEdits((x) => { const n = { ...x }; if (e.target.value === cellValue(d)) delete n[k]; else n[k] = e.target.value; return n; })}>
                            <option value="">{def}</option>
                            {w.shifts.map((s) => <option key={s.id} value={String(s.id)}>{s.name} {s.start}–{s.end}</option>)}
                            <option value="off">Day off</option>
                          </select>
                        </td>);
                    })}
                  </tr>))}</tbody>
              </table></div>
            {w.closed_months.length > 0 && <p className="ui-callout">Payroll for {w.closed_months.join(", ")} is handed to Finance: those days cannot change.</p>}
            <div className="buttons"><button className="primary" disabled={save.isPending || !Object.keys(edits).length}>
              {Object.keys(edits).length === 1 ? "Save 1 change" : Object.keys(edits).length ? `Save ${Object.keys(edits).length} changes` : "Save changes"}</button></div>
            {save.isError && <p className="error" role="alert">{errorText(save.error)}</p>}
            {save.isSuccess && <p className="ui-callout info" role="status">Roster saved. {save.data.people === 1 ? "1 person was" : `${save.data.people} people were`} told their roster changed.</p>}
          </form>
        )
      )}
      <p className="ui-help">Lateness is measured from the shift in force that day; time worked on a day off counts as overtime. Leave still counts the company's weekly holidays.</p>
    </section>
  );
}

function Overtime({ self }: { self: string | null }) {
  const qc = useQueryClient();
  const [month, setMonth] = useState(isoDay(new Date()).slice(0, 7));
  const q = useQuery({ queryKey: ["overtime", month], queryFn: () => api.overtimeMonth(month) });
  const approve = useMutation({
    mutationFn: (code: string) => api.approveOvertime(code, month),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["overtime"] }),
  });
  const o = q.data;
  return (
    <section aria-labelledby="ot-title">
      <div className="title-row">
        <h3 id="ot-title">Overtime</h3>
        {o?.closed && <StatusBadge>Handed to Finance</StatusBadge>}
      </div>
      <div className="ui-toolbar">
        <label>Month<input type="month" value={month} onChange={(e) => { if (e.target.value) { approve.reset(); setMonth(e.target.value); } }} /></label>
      </div>
      {q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p> : o && (
        <>
          <p className="ui-help">{o.rule}{o.closed && " This month's payroll is handed to Finance."}</p>
          {approve.isError && <p className="error" role="alert">{errorText(approve.error)}</p>}
          {approve.isSuccess && <p className="ui-callout info" role="status">Approved {hours(approve.data.minutes)} for {approve.data.employee_code}.</p>}
          {o.people.length === 0 ? <EmptyState title="No overtime recorded this month" /> : (
            <div className="table-wrap"><table className="grid"><thead><tr><th>Employee</th><th className="num">Recorded</th><th className="num">Approved</th><th className="num">Paid</th>
              {o.requires_approval && !o.closed && <th><span className="sr-only">Actions</span></th>}</tr></thead>
              <tbody>{o.people.map((r) => (
                <tr key={r.employee_code}>
                  <td>{r.employee_code} <span className="muted">{r.employee_name}</span></td><td className="num">{hours(r.recorded)}</td><td className="num">{hours(r.approved)}</td>
                  <td className="num">{r.eligible ? hours(r.counted) : <StatusBadge>Not eligible</StatusBadge>}</td>
                  {o.requires_approval && !o.closed && <td className="actions">{r.waiting > 0 && r.employee_code !== self &&
                    <button disabled={approve.isPending} onClick={() => approve.mutate(r.employee_code)}>Approve {hours(r.waiting)}</button>}</td>}
                </tr>))}</tbody></table></div>
          )}
        </>
      )}
    </section>
  );
}
