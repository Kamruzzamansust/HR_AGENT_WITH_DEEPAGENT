import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, saveCsv } from "../format";
import type { Me } from "../types";
import EmptyState from "../components/ui/EmptyState";
import PageHeader from "../components/ui/PageHeader";
import { Status } from "../components/ui/StatusBadge";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

/** Aggregate views only (groups under 5 are hidden by the views themselves). Queries are read-only and checked by the server. */
export default function AnalyticsPage({ user }: { user: Me }) {
  const tabs: Tab[] = [
    ...(user.permissions.includes("analytics.query") ? [{ id: "query", label: "Ask the data" }] : []),
    ...(user.permissions.includes("report.monthly") ? [{ id: "monthly", label: "Monthly report" }] : []),
  ];
  const [tab, setTab] = useTab(tabs.map((t) => t.id));
  const body = <>{tab === "query" && <Query />}{tab === "monthly" && <Monthly />}</>;
  return (
    <div className="page">
      <PageHeader title="Analytics" description="Aggregate views only. Groups under 5 people are hidden." />
      {tabs.length > 1 ? <Tabs tabs={tabs} active={tab} onChange={setTab} label="Analytics sections">{body}</Tabs> : body}
    </div>
  );
}

function Query() {
  const views = useQuery({ queryKey: ["analytics", "views"], queryFn: api.analyticsViews });
  const [sql, setSql] = useState("select * from analytics.v_headcount");
  const run = useMutation({ mutationFn: () => api.analyticsQuery(sql) });
  const exportCsv = () => run.data && saveCsv("analytics.csv", [run.data.columns, ...run.data.rows]);
  return (
    <section aria-labelledby="query-title">
      <h3 id="query-title">Ask the data</h3>
      <details className="ui-card">
        <summary>Views you may query</summary>
        {views.data?.map((v) => (
          <div key={v.view}><code>analytics.{v.view}</code> <span className="muted">{v.description}</span>
            <ul className="plain-list">{v.columns.map((c) => <li key={c.name}><code>{c.name}</code> ({c.type}): {c.meaning}</li>)}</ul></div>
        ))}
      </details>
      <form className="form" onSubmit={(e) => { e.preventDefault(); run.mutate(); }}>
        <label className="wide">Query (a single read-only SELECT on the views above)<textarea rows={4} maxLength={4000} spellCheck={false} value={sql} onChange={(e) => setSql(e.target.value)} /></label>
        <div className="buttons wide"><button className="primary" disabled={run.isPending}>Run the query</button>{run.data && <button type="button" onClick={exportCsv}>Export CSV</button>}</div>
      </form>
      {run.isError && <p className="error" role="alert">{errorText(run.error)}</p>}
      {run.data && (
        <>
          <p className="ui-help" role="status"><span className="ui-num">{run.data.row_count}</span> row(s){run.data.truncated ? ", truncated" : ""}.</p>
          <div className="scroll"><div className="table-wrap"><table className="grid"><thead><tr>{run.data.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
            <tbody>{run.data.rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j}>{v == null ? "" : String(v)}</td>)}</tr>)}</tbody></table></div></div>
        </>
      )}
    </section>
  );
}

function Monthly() {
  const [month, setMonth] = useState("");
  const [jobId, setJobId] = useState<number | null>(null);
  const qc = useQueryClient();
  const recent = useQuery({ queryKey: ["analytics", "jobs"], queryFn: api.myReportJobs });
  const start = useMutation({ mutationFn: () => api.startMonthlyReport(month), onSuccess: (j) => { setJobId(j.job_id); qc.invalidateQueries({ queryKey: ["analytics", "jobs"] }); } });
  const job = useQuery({
    queryKey: ["analytics", "job", jobId], queryFn: () => api.reportJob(jobId as number), enabled: jobId !== null,
    refetchInterval: (q) => (["queued", "running"].includes(q.state.data?.status ?? "queued") ? 3000 : false),
  });
  const download = useMutation({ mutationFn: (name: string) => api.downloadProtected(`/api/v1/reports/monthly/${encodeURIComponent(name)}`, name) });
  const r = job.data?.report;
  return (
    <section aria-labelledby="monthly-title">
      <h3 id="monthly-title">Monthly report</h3>
      <form className="inline-form" onSubmit={(e) => { e.preventDefault(); start.mutate(); }}>
        <label>Month (empty: the last full month)<input type="month" value={month} onChange={(e) => setMonth(e.target.value)} /></label>
        <button className="primary" disabled={start.isPending || ["queued", "running"].includes(job.data?.status ?? "")}>Prepare report</button>
      </form>
      {(start.error ?? download.error ?? job.error) && <p className="error" role="alert">{errorText(start.error ?? download.error ?? job.error)}</p>}
      {job.data && !r && (job.data.status === "failed"
        ? <p className="ui-callout bad" role="alert">The report failed: {job.data.error}</p>
        : <p className="ui-callout info" role="status">Preparing the report <Status value={job.data.status} /></p>)}
      {r && (
        <>
          <dl className="facts">{Object.entries(r.headline).map(([k, v]) => <div key={k}><dt>{k}</dt><dd className="ui-num">{v}</dd></div>)}</dl>
          <ul className="plain-list">{r.highlights.map((h) => <li key={h}>{h}</li>)}</ul>
          <div className="buttons">{Object.values(r.files).map((name) => <button key={name} disabled={download.isPending} onClick={() => download.mutate(name)}>Download {name}</button>)}</div>
        </>
      )}
      <h3>My recent reports</h3>
      {!recent.data ? null : recent.data.length === 0 ? <EmptyState title="No reports prepared yet" /> : (
        <>
          <div className="table-wrap"><table className="grid"><thead><tr><th>Month</th><th>Status</th><th><span className="sr-only">Actions</span></th></tr></thead>
            <tbody>{recent.data.map((j) => (
              <tr key={j.job_id}><td className="ui-num">{j.month}</td><td><span className="badges"><Status value={j.status} />{j.error && <span className="muted">{j.error}</span>}</span></td>
                <td className="actions">{j.job_id !== jobId && j.status !== "failed" && <button onClick={() => setJobId(j.job_id)}>{j.status === "done" ? "Open" : "Follow"}</button>}</td></tr>
            ))}</tbody></table></div>
        </>
      )}
    </section>
  );
}
