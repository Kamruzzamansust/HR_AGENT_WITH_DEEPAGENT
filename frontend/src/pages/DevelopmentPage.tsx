import { useQuery } from "@tanstack/react-query";
import * as api from "../api";
import type { Me } from "../types";
import Courses from "./Courses";
import { Development } from "./Development";
import PageHeader from "../components/ui/PageHeader";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

const TABS: Tab[] = [{ id: "skills", label: "Skills and training" }, { id: "courses", label: "Courses" }];

/** The person's own development: latest appraisal, skill gaps, mandatory training and any PIP. */
export default function DevelopmentPage({ user }: { user: Me }) {
  const summary = useQuery({ queryKey: ["development", "summary"], queryFn: () => api.appraisalSummary() });
  const latest = summary.data?.facts.latest;
  const [tab, setTab] = useTab(TABS.map((t) => t.id));
  return (
    <div className="page">
      <PageHeader title="My development" description="Your skill gaps, mandatory training and courses."
        meta={latest && <>
          <span>Latest appraisal {latest.cycle}</span>
          <span className="ui-num">Rating {latest.rating} / 5 ({latest.rating_label})</span>
          <span className="ui-num">KPI achievement {latest.kpi_achievement_pct}%</span>
        </>} />
      <Tabs tabs={TABS} active={tab} onChange={setTab} label="Development sections">
        {tab === "skills" && <Development user={user} />}
        {tab === "courses" && <Courses />}
      </Tabs>
    </div>
  );
}
