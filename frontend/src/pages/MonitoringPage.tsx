import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Finding, Me } from "../types";

/** Scheduled checks and planning signals for HR. Every finding is a flag for a person to look at, never a decision. */
export default function MonitoringPage({ user }: { user: Me }) {
  const can = (p: string) => user.permissions.includes(p);
  return (
    <div className="page">
      <h2>Monitoring and insights</h2>
      {["monitor.read", "compliance.read", "anomaly.read", "anomaly.payroll"].some(can) && <Monitors canRun={can("monitor.run")} />}
      {can("forecast.read") && <ForecastSection />}
      {can("policy.conflicts") && <Conflicts />}
      {can("feedback.read") && <Feedback />}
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
    <section>
      <h3>Checks</h3>
      {overview.isError && <p className="error">{errorText(overview.error)}</p>}
      <table className="grid"><thead><tr><th>Check</th><th>Open findings</th><th>Last run</th><th></th></tr></thead>
        <tbody>{overview.data?.map((m) => (
          <tr key={m.monitor}><td><button className="link" onClick={() => setMonitor(m.monitor)}>{humanize(m.monitor.replace(":", " "))}</button></td><td>{m.open_findings}</td>
            <td>{m.last_run ? `${m.last_run.slice(0, 16).replace("T", " ")} · ${m.last_status}` : <span className="muted">never run</span>}</td>
            <td>{canRun && <button disabled={run.isPending} onClick={() => run.mutate(m.monitor)}>Run now</button>}</td></tr>
        ))}</tbody></table>
      {run.isError && <p className="error">{errorText(run.error)}</p>}
      <h3>Findings{monitor && ` · ${humanize(monitor.replace(":", " "))}`} {monitor && <button className="link" onClick={() => setMonitor("")}>all checks</button>}</h3>
      <label className="inline">Show<select value={status} onChange={(e) => setStatus(e.target.value)}>
        {["open", "acknowledged", "resolved", "all"].map((s) => <option key={s} value={s}>{humanize(s)}</option>)}</select></label>
      {list.isPending ? <p className="muted">Loading…</p> : list.isError ? <p className="error">{errorText(list.error)}</p> : list.data.length === 0 ? <p className="muted">Nothing here.</p> : (
        <ul className="stack">{list.data.map((f) => <FindingCard key={f.id} f={f} />)}</ul>
      )}
      <p className="muted">Statutory limits used by the checks are placeholders until legal confirms them.</p>
    </section>
  );
}

function FindingCard({ f }: { f: Finding }) {
  const qc = useQueryClient();
  const [note, setNote] = useState("");
  const ack = useMutation({ mutationFn: () => api.acknowledgeFinding(f.id, note.trim()), onSuccess: () => ["monitoring", "dashboard"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })) });
  return (
    <li className="card">
      <strong>{humanize(f.severity)} · {humanize(f.monitor.replace(":", " "))}{f.employee_code && <> · <Link to={`/people/${f.employee_code}`}>{f.employee_code}</Link></>} <span className="muted">since {f.first_seen.slice(0, 10)}</span></strong>
      <span>{f.detail}</span>
      {f.acknowledged || f.status !== "open" ? <span className="muted">{humanize(f.status)}{f.note ? `: ${f.note}` : ""}</span> : (
        <form className="inline-form" onSubmit={(e) => { e.preventDefault(); ack.mutate(); }}>
          <label>Note (optional, no personal or medical detail)<input maxLength={200} value={note} onChange={(e) => setNote(e.target.value)} /></label>
          <button disabled={ack.isPending}>Acknowledge</button>
          {ack.isError && <span className="error"> {errorText(ack.error)}</span>}
        </form>
      )}
    </li>
  );
}

function ForecastSection() {
  const q = useQuery({ queryKey: ["insights", "forecast"], queryFn: api.headcountForecast });
  if (q.isError) return <p className="error">{errorText(q.error)}</p>;
  if (!q.data) return null;
  const f = q.data;
  return (
    <section>
      <h3>Headcount forecast</h3>
      <p>{f.headcount_now} people now ({f.as_of}). About {f.expected_leavers_in_period} expected to leave in the period; {f.replacement_hires_to_hold_headcount} hires would hold headcount.</p>
      <table className="grid"><thead><tr><th>Month</th><th>Headcount</th><th>Range</th><th>Joiners</th><th>Leavers</th></tr></thead>
        <tbody>{f.forecast.map((m) => <tr key={m.month}><td>{m.month}</td><td>{m.headcount}</td><td>{m.low}–{m.high}</td><td>{m.joiners}</td><td>{m.leavers}</td></tr>)}</tbody></table>
      <p className="muted">{f.method} {f.caveat}</p>
    </section>
  );
}

function Conflicts() {
  const q = useQuery({ queryKey: ["insights", "conflicts"], queryFn: api.policyConflicts });
  if (q.isError) return <p className="error">{errorText(q.error)}</p>;
  if (!q.data) return null;
  return (
    <section>
      <h3>Policy conflicts</h3>
      {q.data.conflicts.length === 0 ? <p className="muted">No conflicts across {q.data.checked_topics} topics.</p> : q.data.conflicts.map((c) => (
        <div key={c.topic} className="card">
          <strong>{humanize(c.topic)}</strong>
          <ul>{c.statements.map((s) => <li key={`${s.document}-${s.version}-${s.section}`}>{s.document} v{s.version} §{s.section}: {s.value} {c.unit} <span className="muted">"{s.clause}"</span></li>)}</ul>
          <span className="muted">{c.suggested_source}. {c.decision}.</span>
        </div>
      ))}
    </section>
  );
}

function Feedback() {
  const q = useQuery({ queryKey: ["insights", "feedback"], queryFn: () => api.feedbackSummary(6) });
  if (q.isError) return <p className="error">{errorText(q.error)}</p>;
  if (!q.data) return null;
  const f = q.data;
  return (
    <section>
      <h3>Anonymous feedback (last 6 months)</h3>
      {!f.shown ? <p className="muted">{f.reason}</p> : (
        <>
          <p>{f.responses} responses, average {f.average_rating} / 5.</p>
          <table className="grid"><thead><tr><th>Topic</th><th>Responses</th><th>Average</th><th>Rated 1–2</th><th>Tone</th><th>Words used by 5 or more</th></tr></thead>
            <tbody>{f.topics.map((t) => <tr key={t.topic}><td>{humanize(t.topic)}</td><td>{t.responses}</td><td>{t.average_rating}</td><td>{t.low_ratings_pct}%</td>
              <td>{t.average_sentiment ?? "—"}</td><td>{t.common_words.map(([w, n]) => `${w} (${n})`).join(", ") || "—"}</td></tr>)}</tbody></table>
          {f.topics_hidden_small_group ? <p className="muted">{f.topics_hidden_small_group} topic(s) had fewer than 5 responses and are not shown.</p> : null}
          {f.by_month && f.by_month.length > 0 && <p>By month: {f.by_month.map((m) => `${m.month} ${m.average_rating} (${m.responses})`).join(" · ")}</p>}
          <p className="muted">{f.note}</p>
        </>
      )}
    </section>
  );
}
