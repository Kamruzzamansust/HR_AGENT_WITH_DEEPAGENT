import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { GrievanceCase, Me } from "../types";

const CATEGORIES = ["Workplace harassment", "Manager-related issues", "Salary dispute", "Workplace conflict", "Discrimination", "Workplace safety", "Unfair treatment", "Other"];

/** Raise a concern (a category only: the assigned HR officer takes the details in confidence) and follow your cases; officers see their case list. */
export default function GrievancesPage({ user }: { user: Me }) {
  const officer = ["grievance.read_assigned", "grievance.read_all"].some((p) => user.permissions.includes(p));
  return (
    <div className="page">
      <h2>Grievances</h2>
      <Raise />
      <Mine />
      {officer && <Cases />}
    </div>
  );
}

function Raise() {
  const qc = useQueryClient();
  const [category, setCategory] = useState(CATEGORIES[0]);
  const go = useMutation({ mutationFn: () => api.raiseGrievance(category), onSuccess: () => qc.invalidateQueries({ queryKey: ["grievances"] }) });
  return (
    <section>
      <h3>Raise a concern</h3>
      <p className="muted">Choose the kind of concern only. Do not write details here: an HR officer contacts you and takes them in confidence.</p>
      <form className="inline-form" onSubmit={(e) => { e.preventDefault(); if (window.confirm(`Raise a "${category}" concern? An HR officer will contact you.`)) go.mutate(); }}>
        <label>Kind of concern<select value={category} onChange={(e) => setCategory(e.target.value)}>{CATEGORIES.map((c) => <option key={c}>{c}</option>)}</select></label>
        <button className="primary" disabled={go.isPending}>Raise</button>
      </form>
      {go.isError && <p className="error">{errorText(go.error)}</p>}
      {go.isSuccess && <p role="status">{go.data.message} Case {go.data.case_code}.</p>}
    </section>
  );
}

function Table({ rows, officer }: { rows: GrievanceCase[]; officer: boolean }) {
  return (
    <table className="grid"><thead><tr><th>Case</th><th>Kind</th><th>Severity</th><th>Status</th><th>Raised</th><th>Acknowledge by</th>{officer && <th>Mine</th>}</tr></thead>
      <tbody>{rows.map((g) => (
        <tr key={g.case_code}>
          <td>{officer ? <Link to={`/grievances/${g.case_code}`}>{g.case_code}</Link> : g.case_code}</td><td>{g.category}</td><td>{humanize(g.severity)}</td><td>{humanize(g.status)}</td>
          <td>{g.created_at.slice(0, 10)}</td><td>{g.acknowledged ? "Acknowledged" : g.acknowledge_by}{g.acknowledge_overdue && <strong className="error"> · overdue</strong>}</td>
          {officer && <td>{g.assigned_to_me ? "Yes" : ""}</td>}
        </tr>
      ))}</tbody></table>
  );
}

function Mine() {
  const q = useQuery({ queryKey: ["grievances", "mine"], queryFn: api.myGrievances });
  if (q.isError) return <p className="error">{errorText(q.error)}</p>;
  if (!q.data?.length) return null;
  return <section><h3>My cases</h3><Table rows={q.data} officer={false} /></section>;
}

function Cases() {
  const [status, setStatus] = useState("");
  const q = useQuery({ queryKey: ["grievances", "cases", status], queryFn: () => api.grievanceCases(status || undefined) });
  return (
    <section>
      <h3>Cases I handle</h3>
      <label className="inline">Status<select value={status} onChange={(e) => setStatus(e.target.value)}>
        <option value="">All</option>{["open", "in_review", "resolved"].map((s) => <option key={s} value={s}>{humanize(s)}</option>)}</select></label>
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <p className="muted">No cases.</p> : <Table rows={q.data} officer />}
      <p className="muted">Every opening of a case is recorded. The assistant never sees who raised a case or the case notes.</p>
    </section>
  );
}
