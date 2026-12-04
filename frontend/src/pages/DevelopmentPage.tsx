import { useQuery } from "@tanstack/react-query";
import * as api from "../api";
import type { Me } from "../types";
import Courses from "./Courses";
import { Development } from "./Development";

/** The person's own development: latest appraisal, skill gaps, mandatory training and any PIP. */
export default function DevelopmentPage({ user }: { user: Me }) {
  const summary = useQuery({ queryKey: ["development", "summary"], queryFn: () => api.appraisalSummary() });
  const latest = summary.data?.facts.latest;
  return (
    <div className="page">
      <h2>My development</h2>
      {latest && <p>Latest appraisal: {latest.cycle}, rating {latest.rating} / 5 ({latest.rating_label}), KPI achievement {latest.kpi_achievement_pct}%.</p>}
      <Development user={user} />
      <Courses />
    </div>
  );
}
