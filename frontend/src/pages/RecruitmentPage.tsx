import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Me } from "../types";
import VacancyForm from "./VacancyForm";

export default function RecruitmentPage({ user }: { user: Me }) {
  const q = useQuery({ queryKey: ["vacancies"], queryFn: api.vacancies });
  const [adding, setAdding] = useState(false);
  return (
    <div className="page">
      <div className="page-head">
        <h2>Recruitment</h2>
        {user.permissions.includes("recruit.manage") && !adding && <button className="primary" onClick={() => setAdding(true)}>Open a vacancy</button>}
      </div>
      {adding && <VacancyForm onDone={() => setAdding(false)} />}
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <p className="muted">No vacancies.</p> : (
        <table className="grid"><thead><tr><th>Vacancy</th><th>Status</th><th>Openings</th><th>Applications</th><th>Screened</th><th>Skills</th></tr></thead>
          <tbody>{q.data.map((v) => (
            <tr key={v.code}><td><Link to={`/recruitment/${v.code}`}>{v.title}</Link> <span className="muted">{v.code}</span></td><td>{humanize(v.status)}</td>
              <td>{v.openings}</td><td>{v.applications}</td><td>{v.screened}</td><td>{v.required_skills.join(", ")}</td></tr>
          ))}</tbody></table>
      )}
    </div>
  );
}
