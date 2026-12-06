import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText } from "../format";
import type { Me } from "../types";
import VacancyForm from "./VacancyForm";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import { Status } from "../components/ui/StatusBadge";

export default function RecruitmentPage({ user }: { user: Me }) {
  const q = useQuery({ queryKey: ["vacancies"], queryFn: api.vacancies });
  const manage = user.permissions.includes("recruit.manage");
  const [adding, setAdding] = useState(false);
  const [saved, setSaved] = useState("");
  const openForm = () => { setSaved(""); setAdding(true); };
  const add = manage && <button className="primary" onClick={openForm}>Open a vacancy</button>;
  return (
    <div className="page">
      <PageHeader title="Recruitment" description="Vacancies, their candidates and where each application stands. Screening scores are advisory: people decide." actions={add} />
      {saved && <p className="ui-callout info" role="status">Vacancy <Link to={`/recruitment/${saved}`}>{saved}</Link> is open.</p>}
      <Drawer open={adding} title="Open a vacancy" onClose={() => setAdding(false)}>
        <VacancyForm onDone={() => setAdding(false)} onSaved={setSaved} />
      </Drawer>
      {q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p> : q.data.length === 0 ? <EmptyState title="No vacancies yet" action={add}>Open a vacancy to start adding candidates.</EmptyState> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Vacancy</th><th>Status</th><th className="num">Openings</th><th className="num">Applications</th><th className="num">Screened</th><th>Skills</th></tr></thead>
          <tbody>{q.data.map((v) => (
            <tr key={v.code}><td><Link to={`/recruitment/${v.code}`}>{v.title}</Link> <span className="muted ui-num">{v.code}</span></td><td><Status value={v.status} /></td>
              <td className="num">{v.openings}</td><td className="num">{v.applications}</td><td className="num">{v.screened}</td><td>{v.required_skills.join(", ")}</td></tr>
          ))}</tbody></table></div>
      )}
    </div>
  );
}
