import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Me } from "../types";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import { Status } from "../components/ui/StatusBadge";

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
      <PageHeader title="People" description="Find a colleague by name, code or email, or browse by department."
        meta={people.data && <span className="ui-num">{people.data.total} {people.data.total === 1 ? "person" : "people"}</span>}
        actions={user.permissions.includes("employee.create") && <Link className="button primary" to="/people/new">Add an employee</Link>} />
      <form className="ui-toolbar" role="search" onSubmit={(e) => { e.preventDefault(); filter(() => setSearch(q.trim())); }}>
        <label>Name, code or email<input type="search" value={q} onChange={(e) => setQ(e.target.value)} /></label>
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
        <button type="submit">Search</button>
      </form>
      {people.isPending ? <Loading /> : people.isError ? <p className="error" role="alert">{errorText(people.error)}</p> : people.data.items.length === 0 ? (
        <EmptyState title="No people match" action={(search || department || status) ? <button onClick={() => { setQ(""); filter(() => { setSearch(""); setDepartment(""); setStatus(""); }); }}>Clear the filters</button> : undefined}>
          Try another name or code, or a different department.
        </EmptyState>
      ) : (
        <>
          <div className="table-wrap"><table className="grid">
            <thead><tr><th>Name</th><th>Code</th><th>Department</th><th>Designation</th><th>Manager</th>{hr && <><th>Status</th><th>Joined</th></>}</tr></thead>
            <tbody>{people.data.items.map((p) => (
              <tr key={p.employee_code}>
                <td><Link to={`/people/${p.employee_code}`}>{p.full_name}</Link></td><td className="ui-num">{p.employee_code}</td><td>{p.department ?? "—"}</td>
                <td>{p.designation ?? "—"}</td><td>{p.manager ?? "—"}</td>
                {hr && <><td><Status value={p.status} /></td><td>{p.join_date}</td></>}
              </tr>
            ))}</tbody>
          </table></div>
          {pages > 1 && (
            <nav className="pager" aria-label="Pages">
              <button disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
              <span className="ui-num">Page {page} of {pages}</span>
              <button disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
            </nav>
          )}
        </>
      )}
    </div>
  );
}
