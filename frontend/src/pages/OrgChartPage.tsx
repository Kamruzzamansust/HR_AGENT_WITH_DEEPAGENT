import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText } from "../format";
import { buildTree, type OrgTree } from "../org";
import type { Me } from "../types";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";

function Branch({ node, pay }: { node: OrgTree; pay?: Map<string, number | null | undefined> }) {
  const gross = pay?.get(node.employee_code);
  const label = <><Link to={`/people/${node.employee_code}`}>{node.full_name}</Link> <span className="muted">{node.designation ?? ""}</span>
    {gross ? <> <span className="muted ui-num">{gross.toLocaleString("en-BD")} BDT</span></> : null}</>;
  if (node.reports.length === 0) return <li className="org-leaf">{label}</li>;
  return (
    <li>
      <details open={node.depth < 1}>
        <summary>{label} <span className="muted ui-num">({node.reports.length})</span></summary>
        <ul>{node.reports.map((r) => <Branch key={r.employee_code} node={r} pay={pay} />)}</ul>
      </details>
    </li>
  );
}

/** Today's chart for everyone; HR can pick a past (or future) date and see the chart from the job history, with pay if their role reads pay. */
export default function OrgChartPage({ user }: { user: Me }) {
  const hr = user.permissions.includes("employee.read_all");
  const [day, setDay] = useState("");
  const q = useQuery({ queryKey: ["org"], queryFn: api.orgChart, enabled: !day });
  const past = useQuery({ queryKey: ["org", "as-of", day], queryFn: () => api.orgAsOf(day), enabled: !!day });
  const nodes = day ? past.data?.people.map((p) => ({ employee_code: p.employee_code, full_name: p.full_name ?? p.employee_code, designation: p.designation ?? null,
    department: p.department ?? null, manager_code: p.manager_code ?? null })) : q.data;
  const pay = day && past.data ? new Map(past.data.people.map((p) => [p.employee_code, p.gross])) : undefined;
  const cur = day ? past : q;
  return (
    <div className="page">
      <PageHeader title="Org chart" description={day ? "Built from the job history for the chosen date." : "Who reports to whom today. Open a branch to see the team."}
        meta={day ? <span>As on <span className="ui-num">{day}</span></span> : undefined} />
      {hr && (
        <div className="ui-toolbar">
          <label>On a date (empty for today)<input type="date" value={day} onChange={(e) => setDay(e.target.value)} /></label>
          {day && <button onClick={() => setDay("")}>Show today</button>}
        </div>
      )}
      {day && past.data && <p className="ui-help"><span className="ui-num">{past.data.people.length}</span> people. {past.data.note}</p>}
      {cur.isPending ? <Loading /> : cur.isError ? <p className="error" role="alert">{errorText(cur.error)}</p> : nodes && (nodes.length === 0
        ? <EmptyState title={day ? "Nobody was employed on that date" : "No people to show"} />
        : <ul className="org ui-card">{buildTree(nodes).map((n) => <Branch key={n.employee_code} node={n} pay={pay} />)}</ul>)}
    </div>
  );
}
