import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText } from "../format";
import { buildTree, type OrgTree } from "../org";
import type { Me } from "../types";

function Branch({ node, pay }: { node: OrgTree; pay?: Map<string, number | null | undefined> }) {
  const gross = pay?.get(node.employee_code);
  const label = <><Link to={`/people/${node.employee_code}`}>{node.full_name}</Link> <span className="muted">{node.designation ?? ""}{gross ? ` · ${gross.toLocaleString("en-BD")} BDT` : ""}</span></>;
  if (node.reports.length === 0) return <li className="org-leaf">{label}</li>;
  return (
    <li>
      <details open={node.depth < 1}>
        <summary>{label} <span className="muted">({node.reports.length})</span></summary>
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
      <h2>Org chart{day && <span className="muted"> · on {day}</span>}</h2>
      {hr && <label className="inline">On a date (empty = today)<input type="date" value={day} onChange={(e) => setDay(e.target.value)} /></label>}
      {day && past.data && <p className="muted">{past.data.people.length} people. {past.data.note}</p>}
      {cur.isPending ? <p className="muted">Loading…</p> : cur.isError ? <p className="error">{errorText(cur.error)}</p> : nodes && (
        <ul className="org">{buildTree(nodes).map((n) => <Branch key={n.employee_code} node={n} pay={pay} />)}</ul>
      )}
    </div>
  );
}
