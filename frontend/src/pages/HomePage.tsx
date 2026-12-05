import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import * as api from "../api";
import { routesFor } from "../layout/nav";
import type { Me } from "../types";
import DashboardWidgets from "./DashboardWidgets";

/** Where each count is worked on (only linked when the person may open that page). */
const TARGET: Record<string, string> = {
  my_requests_pending: "/approvals", approvals_waiting: "/approvals", policies_to_read: "/library", open_tasks: "/tasks", open_findings: "/monitoring",
};

export default function HomePage({ user }: { user: Me }) {
  const allowed = routesFor(user);
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ["dashboard"], queryFn: api.dashboard });

  return (
    <div className="page">
      <h2>Welcome{user.full_name ? `, ${user.full_name}` : ""}</h2>
      <p className="muted">{[user.employee_code, user.department].filter(Boolean).join(" · ")}</p>
      {isPending && <p className="muted">Loading…</p>}
      {isError && <p className="error">Could not load your summary. <button onClick={() => refetch()}>Try again</button></p>}
      {data && (
        <ul className="cards">
          {data.map((c) => (
            <li key={c.key} className="card"><span className="card-value">{c.value}</span>
              {TARGET[c.key] && allowed.includes(TARGET[c.key]) ? <Link to={TARGET[c.key]}>{c.label}</Link> : <span>{c.label}</span>}</li>
          ))}
        </ul>
      )}
      <DashboardWidgets />
    </div>
  );
}
