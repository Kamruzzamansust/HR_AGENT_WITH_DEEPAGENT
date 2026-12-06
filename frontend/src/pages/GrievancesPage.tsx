import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { GrievanceCase, Me } from "../types";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

const CATEGORIES = ["Workplace harassment", "Manager-related issues", "Salary dispute", "Workplace conflict", "Discrimination", "Workplace safety", "Unfair treatment", "Other"];

/** Raise a concern (a category only: the assigned HR officer takes the details in confidence) and follow your cases; officers see their case list. */
export default function GrievancesPage({ user }: { user: Me }) {
  const officer = ["grievance.read_assigned", "grievance.read_all"].some((p) => user.permissions.includes(p));
  const tabs: Tab[] = [{ id: "mine", label: "My cases" }, ...(officer ? [{ id: "cases", label: "Cases I handle" }] : [])];
  const [tab, setTab] = useTab(tabs.map((t) => t.id));
  const [raising, setRaising] = useState(false);
  const [done, setDone] = useState("");
  const raise = () => { setDone(""); setRaising(true); };
  return (
    <div className="page">
      <PageHeader title="Grievances" description="Raise a concern in confidence and follow what happens to it."
        actions={<button className="primary" onClick={raise}>Raise a concern</button>} />
      {done && <p className="ui-callout info" role="status">{done}</p>}
      {tabs.length > 1 ? (
        <Tabs tabs={tabs} active={tab} onChange={setTab} label="Grievance lists">
          {tab === "mine" && <Mine onRaise={raise} />}
          {tab === "cases" && <Cases />}
        </Tabs>
      ) : <Mine onRaise={raise} />}
      <Drawer open={raising} title="Raise a concern" onClose={() => setRaising(false)}>
        <Raise onRaised={(msg) => { setRaising(false); setDone(msg); }} />
      </Drawer>
    </div>
  );
}

function Raise({ onRaised }: { onRaised: (message: string) => void }) {
  const qc = useQueryClient();
  const [category, setCategory] = useState(CATEGORIES[0]);
  const go = useMutation({ mutationFn: () => api.raiseGrievance(category), onSuccess: (r) => { qc.invalidateQueries({ queryKey: ["grievances"] }); onRaised(`${r.message} Case ${r.case_code}.`); } });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); if (window.confirm(`Raise a "${category}" concern? An HR officer will contact you.`)) go.mutate(); }}>
      <p className="ui-help wide">Choose the kind of concern only. Do not write details here: an HR officer contacts you and takes them in confidence.</p>
      <label className="wide">Kind of concern<select value={category} onChange={(e) => setCategory(e.target.value)}>{CATEGORIES.map((c) => <option key={c}>{c}</option>)}</select></label>
      <div className="buttons wide"><button className="primary" disabled={go.isPending}>Raise the concern</button></div>
      {go.isError && <p className="error wide" role="alert">{errorText(go.error)}</p>}
    </form>
  );
}

function Table({ rows, officer }: { rows: GrievanceCase[]; officer: boolean }) {
  return (
    <div className="table-wrap"><table className="grid"><thead><tr><th>Case</th><th>Kind</th><th>Severity</th><th>Status</th><th>Raised</th><th>Acknowledge by</th>{officer && <th>Mine</th>}</tr></thead>
      <tbody>{rows.map((g) => (
        <tr key={g.case_code}>
          <td className="ui-num">{officer ? <Link to={`/grievances/${g.case_code}`}>{g.case_code}</Link> : g.case_code}</td><td>{g.category}</td>
          <td><StatusBadge tone={g.severity === "high" || g.severity === "critical" ? "bad" : "neutral"}>{humanize(g.severity)}</StatusBadge></td><td><Status value={g.status} /></td>
          <td className="ui-num">{g.created_at.slice(0, 10)}</td>
          <td><span className="badges">{g.acknowledged ? <StatusBadge tone="good">Acknowledged</StatusBadge> : <span className="ui-num">{g.acknowledge_by}</span>}{g.acknowledge_overdue && <StatusBadge tone="bad">Overdue</StatusBadge>}</span></td>
          {officer && <td>{g.assigned_to_me ? "Yes" : ""}</td>}
        </tr>
      ))}</tbody></table></div>
  );
}

function Mine({ onRaise }: { onRaise: () => void }) {
  const q = useQuery({ queryKey: ["grievances", "mine"], queryFn: api.myGrievances });
  if (q.isPending) return <Loading />;
  if (q.isError) return <p className="error" role="alert">{errorText(q.error)}</p>;
  if (!q.data.length) return <EmptyState title="You have not raised any concerns" action={<button onClick={onRaise}>Raise a concern</button>} />;
  return <Table rows={q.data} officer={false} />;
}

function Cases() {
  const [status, setStatus] = useState("");
  const q = useQuery({ queryKey: ["grievances", "cases", status], queryFn: () => api.grievanceCases(status || undefined) });
  return (
    <>
      <div className="ui-toolbar">
        <label>Status<select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All</option>{["open", "in_review", "resolved"].map((s) => <option key={s} value={s}>{humanize(s)}</option>)}</select></label>
      </div>
      {q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p> : q.data.length === 0 ? <EmptyState title={status ? `No ${humanize(status).toLowerCase()} cases` : "No cases"} /> : <Table rows={q.data} officer />}
      <p className="ui-help">Every opening of a case is recorded. The assistant never sees who raised a case or the case notes.</p>
    </>
  );
}
