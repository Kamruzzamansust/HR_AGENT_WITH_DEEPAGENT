import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import * as api from "../api";
import { routesFor } from "../layout/nav";
import type { DashboardCard, Me } from "../types";
import DashboardWidgets from "./DashboardWidgets";

/** Where each count is worked on (only linked when the person may open that page). */
const TARGET: Record<string, string> = {
  my_requests_pending: "/approvals", approvals_waiting: "/approvals", policies_to_read: "/library", open_tasks: "/tasks", open_findings: "/monitoring",
};

function greeting(now: Date) {
  const h = now.getHours();
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

function Tile({ card, to }: { card: DashboardCard; to?: string }) {
  const clear = card.value === 0;
  const body = (
    <>
      <span className="tile-value ui-num">{card.value}</span>
      <span className="tile-label">{card.label}</span>
      {(clear || to) && <span className={clear ? "tile-hint" : "tile-hint due"}>
        {clear ? "All clear" : "Open"}
        {!clear && (
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="m9 6 6 6-6 6" /></svg>
        )}
      </span>}
    </>
  );
  return <li>{to ? <Link className={clear ? "tile clear" : "tile"} to={to}>{body}</Link> : <div className={clear ? "tile clear" : "tile"}>{body}</div>}</li>;
}

export default function HomePage({ user }: { user: Me }) {
  const allowed = routesFor(user);
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ["dashboard"], queryFn: api.dashboard });
  const now = new Date();
  const first = user.full_name?.split(" ")[0];

  return (
    <div className="ui-page home">
      <div className="home-head">
        <p className="home-date ui-num">{now.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric" })}</p>
        <h2>{greeting(now)}{first ? `, ${first}` : ""}</h2>
        {(user.department || user.employee_code) && (
          <p className="muted">
            {user.department}
            {user.employee_code && <span className="home-code ui-num">{user.employee_code}</span>}
          </p>
        )}
      </div>

      <section aria-labelledby="glance-title" className="ui-tabpanel">
        <h3 id="glance-title" className="ui-section-title">At a glance</h3>
        {isPending && (
          <ul className="tiles" aria-busy="true">
            {[0, 1, 2].map((i) => <li key={i}><div className="tile"><span className="ui-skeleton" style={{ width: "30%", height: 28 }} /><span className="ui-skeleton" style={{ width: "80%" }} /></div></li>)}
          </ul>
        )}
        {isError && <p className="error" role="alert">Could not load your summary. <button onClick={() => refetch()}>Try again</button></p>}
        {data && (
          <ul className="tiles">
            {data.map((c) => <Tile key={c.key} card={c} to={TARGET[c.key] && allowed.includes(TARGET[c.key]) ? TARGET[c.key] : undefined} />)}
          </ul>
        )}
      </section>
      <DashboardWidgets />
    </div>
  );
}
