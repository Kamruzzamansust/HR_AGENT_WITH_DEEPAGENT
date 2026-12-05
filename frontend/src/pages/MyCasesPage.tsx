import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize, when } from "../format";
import type { Me, MyCase } from "../types";

/** A person's own disciplinary cases (shown only when there are any), and line managers' conduct reports about their direct reports. */
export default function MyCasesPage({ user }: { user: Me }) {
  return (
    <div className="page">
      <h2>My cases</h2>
      {user.permissions.includes("discipline.self") && <MyCases />}
      {user.permissions.includes("discipline.report") && <ReportConduct />}
    </div>
  );
}

function MyCases() {
  const q = useQuery({ queryKey: ["discipline", "me"], queryFn: api.myCases });
  if (q.isPending) return <p className="muted">Loading…</p>;
  if (q.isError) return <p className="error">{errorText(q.error)}</p>;
  if (q.data.length === 0) return null;
  return <ul className="stack">{q.data.map((c) => <CaseCard key={c.id} c={c} />)}</ul>;
}

function CaseCard({ c }: { c: MyCase }) {
  const notice = useMutation({ mutationFn: () => api.downloadProtected(api.noticePath(c.id), `notice-${c.id}.pdf`) });
  return (
    <li className="card">
      <strong>Case #{c.id} · {humanize(c.status)}</strong>
      {c.charge_text && <>
        <span className="muted">Show-cause notice of {when(c.charged_at)}</span>
        <pre className="letter">{c.charge_text}</pre>
        <div className="buttons"><button disabled={notice.isPending} onClick={() => notice.mutate()}>Download the notice</button></div>
        {notice.isError && <p className="error">{errorText(notice.error)}</p>}
      </>}
      {c.charge_signature_status === "pending" && <p><Link to="/sign">Sign for receipt</Link>; this confirms you received it, not that you agree.</p>}
      {c.reply_due_on && !c.replied_at && <p>Reply by {c.reply_due_on}.</p>}
      {c.reply_text && <><span className="muted">Your reply of {when(c.replied_at)}</span><pre className="letter">{c.reply_text}</pre></>}
      {c.can_reply && <ReplyForm id={c.id} />}
      {c.suspended_from && <p>Suspended from {c.suspended_from} to {c.suspended_until ?? "further notice"}.</p>}
      {c.hearing_at && <p>Hearing: {when(c.hearing_at)}{c.hearing_place && `, ${c.hearing_place}`}.</p>}
      {c.outcome && <>
        <p>Outcome: {humanize(c.outcome)}{c.decided_at && ` (${when(c.decided_at)})`}</p>
        {c.outcome_note && <pre className="letter">{c.outcome_note}</pre>}
      </>}
      {c.appeal_text && <><span className="muted">Your appeal of {when(c.appealed_at)}</span><pre className="letter">{c.appeal_text}</pre></>}
      {c.appeal_outcome && <><p>Appeal result: {humanize(c.appeal_outcome)}</p>{c.appeal_note && <pre className="letter">{c.appeal_note}</pre>}</>}
      {c.appeal_text && !c.appeal_outcome && <p className="muted">Your appeal is with an HR manager who took no part in the case.</p>}
      {c.can_appeal && <AppealForm id={c.id} due={c.appeal_due_on} />}
    </li>
  );
}

function ReplyForm({ id }: { id: number }) {
  const qc = useQueryClient();
  const [text, setText] = useState("");
  const send = useMutation({ mutationFn: () => api.replyToCase(id, text.trim()), onSuccess: () => qc.invalidateQueries({ queryKey: ["discipline", "me"] }) });
  return (
    <form className="form" onSubmit={(e) => { e.preventDefault(); if (window.confirm("Send your reply? You cannot change it afterwards.")) send.mutate(); }}>
      <label className="wide">Your written explanation<textarea required rows={8} minLength={20} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)} /></label>
      <div className="buttons wide"><button className="primary" disabled={send.isPending}>Send my reply</button></div>
      {send.isError && <p className="error wide">{errorText(send.error)}</p>}
    </form>
  );
}

function AppealForm({ id, due }: { id: number; due?: string | null }) {
  const qc = useQueryClient();
  const [text, setText] = useState("");
  const send = useMutation({ mutationFn: () => api.appealCase(id, text.trim()), onSuccess: () => qc.invalidateQueries({ queryKey: ["discipline", "me"] }) });
  return (
    <form className="form" onSubmit={(e) => { e.preventDefault(); if (window.confirm("Send your appeal? You can appeal only once.")) send.mutate(); }}>
      <label className="wide">Appeal this decision{due && ` (by ${due})`}: your grounds<textarea required rows={8} minLength={20} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)} /></label>
      <div className="buttons wide"><button className="primary" disabled={send.isPending}>Send my appeal</button></div>
      {send.isError && <p className="error wide">{errorText(send.error)}</p>}
    </form>
  );
}

function ReportConduct() {
  const qc = useQueryClient();
  const [code, setCode] = useState("");
  const [text, setText] = useState("");
  const mine = useQuery({ queryKey: ["discipline", "reports"], queryFn: api.myConductReports });
  const send = useMutation({
    mutationFn: () => api.reportConduct(code.trim().toUpperCase(), text.trim()),
    onSuccess: () => { setCode(""); setText(""); qc.invalidateQueries({ queryKey: ["discipline", "reports"] }); },
  });
  return (
    <section>
      <h3>Report a direct report</h3>
      <p className="muted">For line managers: report a conduct issue by someone who reports to you. HR decides what happens next; you see only whether it is open or closed.</p>
      <form className="form" onSubmit={(e) => { e.preventDefault(); send.mutate(); }}>
        <label>Employee code<input required pattern="EMP-[0-9]{1,6}" placeholder="EMP-012" value={code} onChange={(e) => { send.reset(); setCode(e.target.value); }} /></label>
        <label className="wide">What happened (facts: what, when, where, who saw it)<textarea required rows={6} minLength={20} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)} /></label>
        <div className="buttons wide"><button className="primary" disabled={send.isPending}>Send to HR</button></div>
        {send.isError && <p className="error wide">{errorText(send.error)}</p>}
        {send.isSuccess && <p className="wide" role="status">Sent to HR.</p>}
      </form>
      {mine.isError && <p className="error">{errorText(mine.error)}</p>}
      {mine.data && mine.data.length > 0 && <>
        <h3>My reports</h3>
        <table className="grid"><thead><tr><th>Employee</th><th>Sent</th><th>State</th></tr></thead>
          <tbody>{mine.data.map((r) => <tr key={r.id}><td>{r.employee_code} <span className="muted">{r.employee_name}</span></td><td>{r.created_at.slice(0, 10)}</td><td>{humanize(r.state)}</td></tr>)}</tbody></table>
      </>}
    </section>
  );
}
