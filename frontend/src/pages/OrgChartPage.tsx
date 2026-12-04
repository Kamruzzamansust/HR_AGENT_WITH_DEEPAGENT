import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText } from "../format";
import { buildTree, type OrgTree } from "../org";

function Branch({ node }: { node: OrgTree }) {
  const label = <><Link to={`/people/${node.employee_code}`}>{node.full_name}</Link> <span className="muted">{node.designation ?? ""}</span></>;
  if (node.reports.length === 0) return <li className="org-leaf">{label}</li>;
  return (
    <li>
      <details open={node.depth < 1}>
        <summary>{label} <span className="muted">({node.reports.length})</span></summary>
        <ul>{node.reports.map((r) => <Branch key={r.employee_code} node={r} />)}</ul>
      </details>
    </li>
  );
}

export default function OrgChartPage() {
  const q = useQuery({ queryKey: ["org"], queryFn: api.orgChart });
  return (
    <div className="page">
      <h2>Org chart</h2>
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : (
        <ul className="org">{buildTree(q.data).map((n) => <Branch key={n.employee_code} node={n} />)}</ul>
      )}
    </div>
  );
}
