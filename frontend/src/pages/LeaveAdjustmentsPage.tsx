import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Me } from "../types";
import { TYPES } from "./LeavePage";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

/** HR: add leave days to someone's balance (the HR manager approves), see recent credits, and (HR manager) set compensatory leave rules. */
export default function LeaveAdjustmentsPage({ user }: { user: Me }) {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["leave", "credits", "all"], queryFn: api.recentCredits });
  const year = new Date().getFullYear();
  const [f, setF] = useState({ employee_code: "", leave_type: "casual", days: 1, year, reason: "" });
  const [open, setOpen] = useState(false);
  const [done, setDone] = useState("");
  const go = useMutation({
    mutationFn: () => api.creditLeave({ ...f, employee_code: f.employee_code.trim().toUpperCase(), reason: f.reason.trim(),
      year: f.leave_type === "compensatory" ? undefined : f.year }),
    onSuccess: (r) => {
      setDone(`Credit for ${f.employee_code.trim().toUpperCase()} sent to ${r.approver === "HR manager" ? "the HR manager" : r.approver}.${f.leave_type === "compensatory" ? " Compensatory days lapse a set number of days after approval." : ""}`);
      setOpen(false); setF({ ...f, employee_code: "", days: 1, reason: "" }); qc.invalidateQueries({ queryKey: ["leave"] });
    },
  });
  const credit = () => { go.reset(); setDone(""); setOpen(true); };
  const policy = user.permissions.includes("leave.policy");
  const tabs: Tab[] = [{ id: "credits", label: "Recent credits" }, ...(policy ? [{ id: "rules", label: "Leave rules" }] : [])];
  const [tab, setTab] = useTab(tabs.map((t) => t.id));
  return (
    <div className="page">
      <PageHeader title="Leave adjustments" description="Add leave days to a person's balance and follow recent credits."
        actions={<button className="primary" onClick={credit}>Credit leave days</button>} />
      {done && <p className="ui-callout info" role="status">{done}</p>}
      <Tabs tabs={tabs} active={tab} onChange={setTab} label="Leave adjustment sections">
        {tab === "credits" && (
          list.isPending ? <Loading /> : list.isError ? <p className="error" role="alert">{errorText(list.error)}</p> : list.data.length === 0
            ? <EmptyState title="No leave credits yet" action={<button onClick={credit}>Credit leave days</button>} /> : (
            <div className="table-wrap"><table className="grid"><thead><tr><th>Employee</th><th>Type</th><th className="num">Days</th><th>Why</th><th>Status</th><th>Lapses</th></tr></thead>
              <tbody>{list.data.map((c) => (
                <tr key={c.id}><td>{c.employee_code} <span className="muted">{c.employee_name}</span></td><td>{humanize(c.leave_type)}{c.year ? <> <span className="ui-num">{c.year}</span></> : ""}</td><td className="num">{c.days}</td>
                  <td>{c.work_date ? `Worked ${c.work_date}` : c.reason}</td><td><Status value={c.status} /></td><td className="ui-num">{c.expires_on ?? ""}</td></tr>))}</tbody></table></div>
          )
        )}
        {tab === "rules" && <><CompRules /><HomeOfficeRules /></>}
      </Tabs>
      <Drawer open={open} title="Credit leave days" onClose={() => setOpen(false)}>
        <p className="ui-help">Adds days to a person's balance, for example a special grant or a correction. The HR manager approves (an HR manager's own credit goes to their reporting manager); nobody credits their own leave.</p>
        <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
          <label>Employee code<input required pattern="[Ee][Mm][Pp]-[0-9]{1,6}" placeholder="EMP-012" value={f.employee_code} onChange={(e) => { go.reset(); setF({ ...f, employee_code: e.target.value }); }} /></label>
          <label>Leave type<select value={f.leave_type} onChange={(e) => setF({ ...f, leave_type: e.target.value })}>
            {TYPES.filter((t) => t !== "unpaid").map((t) => <option key={t} value={t}>{humanize(t)}</option>)}</select></label>
          <label>Days<input type="number" required min={1} max={30} value={f.days} onChange={(e) => setF({ ...f, days: Number(e.target.value) })} /></label>
          {f.leave_type !== "compensatory" && <label>Year<select value={f.year} onChange={(e) => setF({ ...f, year: Number(e.target.value) })}>
            <option value={year}>{year}</option><option value={year + 1}>{year + 1}</option></select></label>}
          <label className="wide">Reason<input required minLength={5} maxLength={200} value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} /></label>
          <div className="buttons"><button className="primary" disabled={go.isPending}>Send for approval</button><button type="button" onClick={() => setOpen(false)}>Cancel</button></div>
          {go.isError && <p className="error wide" role="alert">{errorText(go.error)}</p>}
        </form>
      </Drawer>
    </div>
  );
}

function CompRules() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["leave", "credits"], queryFn: api.myCredits });
  const [r, setR] = useState({ expires_after_days: 60, min_worked_minutes: 360 });
  useEffect(() => { if (q.data?.offered) setR({ expires_after_days: q.data.expires_after_days ?? 60, min_worked_minutes: q.data.min_worked_minutes ?? 360 }); }, [q.data]);
  const save = useMutation({ mutationFn: () => api.setCompRules(r), onSuccess: () => qc.invalidateQueries({ queryKey: ["leave"] }) });
  return (
    <section aria-labelledby="comp-rules-title">
      <div className="title-row">
        <h3 id="comp-rules-title">Compensatory leave rules</h3>
        {q.data && (q.data.offered ? <StatusBadge tone="good">Offered</StatusBadge> : <StatusBadge>Not offered</StatusBadge>)}
      </div>
      <p className="ui-help">{q.data?.offered ? "" : "Saving turns it on. "}A day worked off earns one leave day, approved by the line manager, and is then
        not paid as overtime. Confirm the numbers with legal (Labour Act).</p>
      <form className="form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
        <label>Lapses after (days)<input type="number" required min={7} max={365} value={r.expires_after_days} onChange={(e) => setR({ ...r, expires_after_days: Number(e.target.value) })} /></label>
        <label>Work needed (minutes)<input type="number" required min={60} max={720} step={30} value={r.min_worked_minutes} onChange={(e) => setR({ ...r, min_worked_minutes: Number(e.target.value) })} /></label>
        <div className="buttons"><button className="primary" disabled={save.isPending}>Save compensatory rules</button></div>
        {save.isError && <p className="error wide" role="alert">{errorText(save.error)}</p>}
        {save.isSuccess && <p className="wide ui-callout info" role="status">Rules saved.</p>}
      </form>
    </section>
  );
}

function HomeOfficeRules() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["home-office"], queryFn: api.myHomeOffice });
  const [r, setR] = useState({ enabled: false, max_days_per_month: 4 });
  useEffect(() => { if (q.data) setR({ enabled: q.data.enabled, max_days_per_month: q.data.max_days_per_month || 4 }); }, [q.data]);
  const save = useMutation({ mutationFn: () => api.setHomeOfficePolicy(r), onSuccess: () => qc.invalidateQueries({ queryKey: ["home-office"] }) });
  return (
    <section aria-labelledby="home-rules-title">
      <div className="title-row">
        <h3 id="home-rules-title">Home office rules</h3>
        {q.data && (q.data.enabled ? <StatusBadge tone="good">Offered</StatusBadge> : <StatusBadge>Not offered</StatusBadge>)}
      </div>
      <p className="ui-help">Staff ask in advance and their line manager approves. An approved day is a full present day with no overtime. Requests already approved stay when you switch it off.</p>
      <form className="form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
        <label className="inline"><input type="checkbox" checked={r.enabled} onChange={(e) => setR({ ...r, enabled: e.target.checked })} /> Offer home office</label>
        <label>Most days a month<input type="number" required min={1} max={22} value={r.max_days_per_month} onChange={(e) => setR({ ...r, max_days_per_month: Number(e.target.value) })} /></label>
        <div className="buttons"><button className="primary" disabled={save.isPending}>Save home office rules</button></div>
        {save.isError && <p className="error wide" role="alert">{errorText(save.error)}</p>}
        {save.isSuccess && <p className="wide ui-callout info" role="status">Rules saved.</p>}
      </form>
    </section>
  );
}
