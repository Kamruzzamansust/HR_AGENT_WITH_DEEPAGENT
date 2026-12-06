import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Finding, Me } from "../types";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatCard from "../components/ui/StatCard";
import StatusBadge, { Status, type Tone } from "../components/ui/StatusBadge";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

const SEVERITY: Record<string, Tone> = { critical: "bad", high: "bad", medium: "warn", warning: "warn", low: "neutral", info: "neutral" };

/** Scheduled checks and planning signals for HR. Every finding is a flag for a person to look at, never a decision. */
export default function MonitoringPage({ user }: { user: Me }) {
  const can = (p: string) => user.permissions.includes(p);
  const tabs: Tab[] = [
    ...(["monitor.read", "compliance.read", "anomaly.read", "anomaly.payroll"].some(can) ? [{ id: "checks", label: "Checks" }] : []),
    ...(can("forecast.read") ? [{ id: "forecast", label: "Headcount forecast" }] : []),
    ...(can("policy.conflicts") ? [{ id: "conflicts", label: "Policy conflicts" }] : []),
    ...(can("feedback.read") ? [{ id: "feedback", label: "Anonymous feedback" }] : []),
  ];
  const [tab, setTab] = useTab(tabs.map((t) => t.id));
  const body = <>
    {tab === "checks" && <Monitors canRun={can("monitor.run")} />}
    {tab === "forecast" && <ForecastSection />}
    {tab === "conflicts" && <Conflicts />}
    {tab === "feedback" && <Feedback />}
  </>;
  return (
    <div className="page">
      <PageHeader title="Monitoring and insights" description="Scheduled checks and planning signals. Every finding is a flag for a person to look at, never a decision." />
      {tabs.length > 1 ? <Tabs tabs={tabs} active={tab} onChange={setTab} label="Monitoring sections">{body}</Tabs> : body}
    </div>
  );
}

function Monitors({ canRun }: { canRun: boolean }) {
  const qc = useQueryClient();
  const overview = useQuery({ queryKey: ["monitoring", "overview"], queryFn: api.monitors });
  const [monitor, setMonitor] = useState("");
  const [status, setStatus] = useState("open");
  const list = useQuery({ queryKey: ["monitoring", "findings", monitor, status], queryFn: () => api.findings(monitor || undefined, status) });
  const run = useMutation({ mutationFn: api.runMonitor, onSuccess: () => ["monitoring", "dashboard"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })) });
  return (
    <>
      <p className="ui-callout">Statutory limits used by the checks are placeholders until legal confirms them.</p>
      <section aria-labelledby="checks-title">
        <h3 id="checks-title">Checks</h3>
        {overview.isPending ? <Loading /> : overview.isError ? <p className="error" role="alert">{errorText(overview.error)}</p> : overview.data.length === 0 ? <EmptyState title="No checks set up" /> : (
          <div className="table-wrap"><table className="grid"><thead><tr><th>Check</th><th className="num">Open findings</th><th>Last run</th>{canRun && <th><span className="sr-only">Actions</span></th>}</tr></thead>
            <tbody>{overview.data.map((m) => (
              <tr key={m.monitor}><td><button className="link" aria-pressed={monitor === m.monitor} onClick={() => setMonitor(m.monitor)}>{humanize(m.monitor.replace(":", " "))}</button></td><td className="num">{m.open_findings}</td>
                <td>{m.last_run ? <span className="badges"><span className="ui-num">{m.last_run.slice(0, 16).replace("T", " ")}</span><Status value={m.last_status} /></span> : <span className="muted">Never run</span>}</td>
                {canRun && <td className="actions"><button disabled={run.isPending} onClick={() => run.mutate(m.monitor)} aria-label={`Run ${humanize(m.monitor.replace(":", " "))} now`}>Run now</button></td>}</tr>
            ))}</tbody></table></div>
        )}
        {run.isError && <p className="error" role="alert">{errorText(run.error)}</p>}
      </section>
      <section aria-labelledby="findings-title">
        <h3 id="findings-title">Findings</h3>
        <div className="ui-toolbar">
          <label>Check<select value={monitor} onChange={(e) => setMonitor(e.target.value)}>
            <option value="">All checks</option>
            {monitor && !overview.data?.some((m) => m.monitor === monitor) && <option value={monitor}>{humanize(monitor.replace(":", " "))}</option>}
            {overview.data?.map((m) => <option key={m.monitor} value={m.monitor}>{humanize(m.monitor.replace(":", " "))}</option>)}</select></label>
          <label>Show<select value={status} onChange={(e) => setStatus(e.target.value)}>
            {["open", "acknowledged", "resolved", "all"].map((s) => <option key={s} value={s}>{humanize(s)}</option>)}</select></label>
        </div>
        {list.isPending ? <Loading /> : list.isError ? <p className="error" role="alert">{errorText(list.error)}</p> : list.data.length === 0 ? <EmptyState title={status === "open" ? "No open findings" : "No findings"} /> : (
          <ul className="stack">{list.data.map((f) => <FindingCard key={f.id} f={f} />)}</ul>
        )}
      </section>
    </>
  );
}

function FindingCard({ f }: { f: Finding }) {
  const qc = useQueryClient();
  const [note, setNote] = useState("");
  const ack = useMutation({ mutationFn: () => api.acknowledgeFinding(f.id, note.trim()), onSuccess: () => ["monitoring", "dashboard"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })) });
  return (
    <li className="card">
      <span className="title-row">
        <StatusBadge tone={SEVERITY[f.severity] ?? "neutral"}>{humanize(f.severity)}</StatusBadge>
        <strong>{humanize(f.monitor.replace(":", " "))}</strong>
        {f.employee_code && <Link to={`/people/${f.employee_code}`}>{f.employee_code}</Link>}
        <span className="muted ui-num">Since {f.first_seen.slice(0, 10)}</span>
      </span>
      <span>{f.detail}</span>
      {f.acknowledged || f.status !== "open" ? <span className="badges"><Status value={f.status} />{f.note && <span className="muted">{f.note}</span>}</span> : (
        <form className="inline-form" onSubmit={(e) => { e.preventDefault(); ack.mutate(); }}>
          <label>Note (optional, no personal or medical detail)<input maxLength={200} value={note} onChange={(e) => setNote(e.target.value)} /></label>
          <button disabled={ack.isPending}>Acknowledge the finding</button>
        </form>
      )}
      {ack.isError && <p className="error" role="alert">{errorText(ack.error)}</p>}
    </li>
  );
}

function ForecastSection() {
  const q = useQuery({ queryKey: ["insights", "forecast"], queryFn: api.headcountForecast });
  if (q.isError) return <p className="error" role="alert">{errorText(q.error)}</p>;
  if (!q.data) return <Loading />;
  const f = q.data;
  return (
    <section aria-labelledby="forecast-title">
      <h3 id="forecast-title">Headcount forecast</h3>
      <div className="ui-stats">
        <StatCard label="People now" value={<span className="ui-num">{f.headcount_now}</span>} hint={`As of ${f.as_of}`} />
        <StatCard label="Expected to leave in the period" value={<span className="ui-num">{f.expected_leavers_in_period}</span>} />
        <StatCard label="Hires to hold headcount" value={<span className="ui-num">{f.replacement_hires_to_hold_headcount}</span>} />
      </div>
      <div className="table-wrap"><table className="grid"><thead><tr><th>Month</th><th className="num">Headcount</th><th className="num">Range</th><th className="num">Joiners</th><th className="num">Leavers</th></tr></thead>
        <tbody>{f.forecast.map((m) => <tr key={m.month}><td className="ui-num">{m.month}</td><td className="num">{m.headcount}</td><td className="num">{m.low} to {m.high}</td><td className="num">{m.joiners}</td><td className="num">{m.leavers}</td></tr>)}</tbody></table></div>
      <p className="ui-help">{f.method} {f.caveat}</p>
    </section>
  );
}

function Conflicts() {
  const q = useQuery({ queryKey: ["insights", "conflicts"], queryFn: api.policyConflicts });
  if (q.isError) return <p className="error" role="alert">{errorText(q.error)}</p>;
  if (!q.data) return <Loading />;
  return (
    <section aria-labelledby="conflicts-title">
      <h3 id="conflicts-title">Policy conflicts</h3>
      {q.data.conflicts.length === 0 ? <EmptyState title="No conflicts found">Checked <span className="ui-num">{q.data.checked_topics}</span> topics.</EmptyState> : (
        <ul className="stack">{q.data.conflicts.map((c) => (
          <li key={c.topic} className="ui-card">
            <span className="title-row"><h4>{humanize(c.topic)}</h4><StatusBadge tone="warn">Conflict</StatusBadge></span>
            <ul className="plain-list">{c.statements.map((s) => <li key={`${s.document}-${s.version}-${s.section}`}>{s.document} v{s.version} section {s.section}: <span className="ui-num">{s.value}</span> {c.unit} <span className="muted">"{s.clause}"</span></li>)}</ul>
            <span className="ui-help">{c.suggested_source}. {c.decision}.</span>
          </li>
        ))}</ul>
      )}
    </section>
  );
}

function Feedback() {
  const q = useQuery({ queryKey: ["insights", "feedback"], queryFn: () => api.feedbackSummary(6) });
  if (q.isError) return <p className="error" role="alert">{errorText(q.error)}</p>;
  if (!q.data) return <Loading />;
  const f = q.data;
  return (
    <section aria-labelledby="feedback-title">
      <h3 id="feedback-title">Anonymous feedback, last 6 months</h3>
      {!f.shown ? <EmptyState title="Not shown">{f.reason}</EmptyState> : (
        <>
          <div className="ui-stats">
            <StatCard label="Responses" value={<span className="ui-num">{f.responses}</span>} />
            <StatCard label="Average rating" value={<span className="ui-num">{f.average_rating} of 5</span>} />
          </div>
          <div className="table-wrap"><table className="grid"><thead><tr><th>Topic</th><th className="num">Responses</th><th className="num">Average</th><th className="num">Rated 1 or 2</th><th className="num">Tone</th><th>Words used by 5 or more</th></tr></thead>
            <tbody>{f.topics.map((t) => <tr key={t.topic}><td>{humanize(t.topic)}</td><td className="num">{t.responses}</td><td className="num">{t.average_rating}</td><td className="num">{t.low_ratings_pct}%</td>
              <td className="num">{t.average_sentiment ?? "—"}</td><td>{t.common_words.map(([w, n]) => `${w} (${n})`).join(", ") || "—"}</td></tr>)}</tbody></table></div>
          {f.topics_hidden_small_group ? <p className="ui-help">{f.topics_hidden_small_group} topic(s) had fewer than 5 responses and are not shown.</p> : null}
          {f.by_month && f.by_month.length > 0 && (
            <div className="table-wrap"><table className="grid"><caption className="sr-only">Average rating by month</caption><thead><tr><th>Month</th><th className="num">Average</th><th className="num">Responses</th></tr></thead>
              <tbody>{f.by_month.map((m) => <tr key={m.month}><td className="ui-num">{m.month}</td><td className="num">{m.average_rating}</td><td className="num">{m.responses}</td></tr>)}</tbody></table></div>
          )}
          <p className="ui-help">{f.note}</p>
        </>
      )}
    </section>
  );
}
