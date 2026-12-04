import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Me } from "../types";

const SIZE = 25;

export default function PeoplePage({ user }: { user: Me }) {
  const hr = user.permissions.includes("employee.read_all");
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const [department, setDepartment] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const lists = useQuery({ queryKey: ["masterdata"], queryFn: api.masterData });
  const people = useQuery({
    queryKey: ["people", search, department, status, page],
    queryFn: () => api.people({ q: search, department, status, page, page_size: SIZE }),
    placeholderData: keepPreviousData,
  });
  const pages = people.data ? Math.max(1, Math.ceil(people.data.total / SIZE)) : 1;
  const filter = (f: () => void) => { f(); setPage(1); };

  return (
    <div className="page">
      <div className="page-head">
        <h2>People</h2>
        {user.permissions.includes("employee.create") && <Link className="button primary" to="/people/new">Add employee</Link>}
      </div>
      <form className="form" role="search" onSubmit={(e) => { e.preventDefault(); filter(() => setSearch(q.trim())); }}>
        <label>Name, code or email<input value={q} onChange={(e) => setQ(e.target.value)} /></label>
        <label>Department
          <select value={department} onChange={(e) => filter(() => setDepartment(e.target.value))}>
            <option value="">All</option>
            {lists.data?.departments.map((d) => <option key={d.code} value={d.code}>{d.name}</option>)}
          </select>
        </label>
        {hr && (
          <label>Status
            <select value={status} onChange={(e) => filter(() => setStatus(e.target.value))}>
              <option value="">Current staff</option>
              {["active", "probation", "onboarding", "resigned", "terminated"].map((s) => <option key={s} value={s}>{humanize(s)}</option>)}
            </select>
          </label>
        )}
        <div className="buttons"><button type="submit">Search</button></div>
      </form>
      {people.isPending ? <p className="muted">Loading…</p> : people.isError ? <p className="error">{errorText(people.error)}</p> : (
        <>
          <p className="muted">{people.data.total} people</p>
          <table className="grid">
            <thead><tr><th>Name</th><th>Code</th><th>Department</th><th>Designation</th><th>Manager</th>{hr && <><th>Status</th><th>Joined</th></>}</tr></thead>
            <tbody>{people.data.items.map((p) => (
              <tr key={p.employee_code}>
                <td><Link to={`/people/${p.employee_code}`}>{p.full_name}</Link></td><td>{p.employee_code}</td><td>{p.department ?? ""}</td>
                <td>{p.designation ?? ""}</td><td>{p.manager ?? ""}</td>
                {hr && <><td>{humanize(p.status ?? "")}</td><td>{p.join_date}</td></>}
              </tr>
            ))}</tbody>
          </table>
          <nav className="pager" aria-label="Pages">
            <button disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
            <span>Page {page} of {pages}</span>
            <button disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
          </nav>
        </>
      )}
    </div>
  );
}
