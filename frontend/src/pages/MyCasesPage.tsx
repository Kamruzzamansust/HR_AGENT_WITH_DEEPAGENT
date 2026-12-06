import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize, when } from "../format";
import type { Me, MyCase } from "../types";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

/** A person's own disciplinary cases (shown only when there are any), and line managers' conduct reports about their direct reports. */
export default function MyCasesPage({ user }: { user: Me }) {
  const self = user.permissions.includes("discipline.self");
  const reporter = user.permissions.includes("discipline.report");
  const q = useQuery({ queryKey: ["discipline", "me"], queryFn: api.myCases, enabled: self });
  const hasCases = self && (q.isPending || q.isError || q.data.length > 0);
  const tabs: Tab[] = [...(hasCases ? [{ id: "cases", label: "My cases" }] : []), ...(reporter ? [{ id: "reports", label: "Conduct reports" }] : [])];
  const [tab, setTab] = useTab(tabs.map((t) => t.id));
  return (
    <div className="page">
      <PageHeader title="My cases" description={reporter ? "Your own cases, if any, and conduct issues you reported to HR." : "Disciplinary cases about you. Confidential."} />
      {tabs.length === 0 ? <EmptyState title="You have no disciplinary cases" /> : (
        <Tabs tabs={tabs} active={tab} onChange={setTab} label="Case sections">
          {tab === "cases" && (q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p>
            : <ul className="stack">{q.data.map((c) => <CaseCard key={c.id} c={c} />)}</ul>)}
          {tab === "reports" && <ReportConduct />}
        </Tabs>
      )}
    </div>
  );
}

function CaseCard({ c }: { c: MyCase }) {
  const notice = useMutation({ mutationFn: () => api.downloadProtected(api.noticePath(c.id), `notice-${c.id}.pdf`) });
  const [drawer, setDrawer] = useState<"" | "reply" | "appeal">("");
  const [sent, setSent] = useState("");
  const facts: [string, string | null | undefined][] = [
    ["Reply by", c.reply_due_on && !c.replied_at ? c.reply_due_on : null],
    ["Suspended", c.suspended_from ? `${c.suspended_from} to ${c.suspended_until ?? "further notice"}` : null],
    ["Hearing", c.hearing_at ? `${when(c.hearing_at)}${c.hearing_place ? `, ${c.hearing_place}` : ""}` : null],
    ["Outcome", c.outcome ? `${humanize(c.outcome)}${c.decided_at ? ` (${when(c.decided_at)})` : ""}` : null],
    ["Appeal by", c.can_appeal ? c.appeal_due_on : null],
    ["Appeal result", c.appeal_outcome ? humanize(c.appeal_outcome) : null],
  ];
  return (
    <li className="ui-card">
      <div className="row-head">
        <div className="title-row"><h3>Case <span className="ui-num">#{c.id}</span></h3><Status value={c.status} />
          {c.charge_signature_status === "pending" && <StatusBadge tone="warn">Receipt not signed</StatusBadge>}</div>
        <span className="buttons">
          {c.charge_text && <button disabled={notice.isPending} onClick={() => notice.mutate()}>Download the notice</button>}
          {c.can_reply && <button className="primary" onClick={() => { setSent(""); setDrawer("reply"); }}>Write my reply</button>}
          {c.can_appeal && <button className="primary" onClick={() => { setSent(""); setDrawer("appeal"); }}>Appeal the decision</button>}
        </span>
      </div>
      {sent && <p className="ui-callout info" role="status">{sent}</p>}
      {notice.isError && <p className="error" role="alert">{errorText(notice.error)}</p>}
      {c.charge_signature_status === "pending" && <p className="ui-callout"><Link to="/sign">Sign for receipt</Link>; this confirms you received it, not that you agree.</p>}
      {facts.some(([, v]) => v) && <dl className="facts">{facts.filter(([, v]) => v).map(([k, v]) => <div key={k}><dt>{k}</dt><dd className="ui-num">{v}</dd></div>)}</dl>}
      {c.charge_text && <><h4>Show-cause notice <span className="muted ui-num">{when(c.charged_at)}</span></h4><pre className="letter">{c.charge_text}</pre></>}
      {c.reply_text && <><h4>Your reply <span className="muted ui-num">{when(c.replied_at)}</span></h4><pre className="letter">{c.reply_text}</pre></>}
      {c.outcome_note && <><h4>Decision</h4><pre className="letter">{c.outcome_note}</pre></>}
      {c.appeal_text && <><h4>Your appeal <span className="muted ui-num">{when(c.appealed_at)}</span></h4><pre className="letter">{c.appeal_text}</pre></>}
      {c.appeal_note && <><h4>Appeal decision</h4><pre className="letter">{c.appeal_note}</pre></>}
      {c.appeal_text && !c.appeal_outcome && <p className="ui-help">Your appeal is with an HR manager who took no part in the case.</p>}
      {c.can_reply && (
        <Drawer open={drawer === "reply"} title={`Reply to case #${c.id}`} onClose={() => setDrawer("")}>
          <ReplyForm id={c.id} onSent={() => { setDrawer(""); setSent("Your reply was sent."); }} />
        </Drawer>
      )}
      {c.can_appeal && (
        <Drawer open={drawer === "appeal"} title={`Appeal case #${c.id}`} onClose={() => setDrawer("")}>
          <AppealForm id={c.id} due={c.appeal_due_on} onSent={() => { setDrawer(""); setSent("Your appeal was sent."); }} />
        </Drawer>
      )}
    </li>
  );
}

function ReplyForm({ id, onSent }: { id: number; onSent: () => void }) {
  const qc = useQueryClient();
  const [text, setText] = useState("");
  const send = useMutation({ mutationFn: () => api.replyToCase(id, text.trim()), onSuccess: () => { qc.invalidateQueries({ queryKey: ["discipline", "me"] }); onSent(); } });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); if (window.confirm("Send your reply? You cannot change it afterwards.")) send.mutate(); }}>
      <label className="wide">Your written explanation<textarea required rows={8} minLength={20} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)} /></label>
      <p className="ui-help wide">You can send it once and cannot change it afterwards.</p>
      <div className="buttons wide"><button className="primary" disabled={send.isPending}>Send my reply</button></div>
      {send.isError && <p className="error wide" role="alert">{errorText(send.error)}</p>}
    </form>
  );
}

function AppealForm({ id, due, onSent }: { id: number; due?: string | null; onSent: () => void }) {
  const qc = useQueryClient();
  const [text, setText] = useState("");
  const send = useMutation({ mutationFn: () => api.appealCase(id, text.trim()), onSuccess: () => { qc.invalidateQueries({ queryKey: ["discipline", "me"] }); onSent(); } });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); if (window.confirm("Send your appeal? You can appeal only once.")) send.mutate(); }}>
      <label className="wide">Your grounds for appeal{due && ` (by ${due})`}<textarea required rows={8} minLength={20} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)} /></label>
      <p className="ui-help wide">You can appeal only once. An HR manager who took no part in the case decides.</p>
      <div className="buttons wide"><button className="primary" disabled={send.isPending}>Send my appeal</button></div>
      {send.isError && <p className="error wide" role="alert">{errorText(send.error)}</p>}
    </form>
  );
}

function ReportConduct() {
  const qc = useQueryClient();
  const [code, setCode] = useState("");
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const mine = useQuery({ queryKey: ["discipline", "reports"], queryFn: api.myConductReports });
  const send = useMutation({
    mutationFn: () => api.reportConduct(code.trim().toUpperCase(), text.trim()),
    onSuccess: () => { setCode(""); setText(""); setOpen(false); qc.invalidateQueries({ queryKey: ["discipline", "reports"] }); },
  });
  const report = () => { send.reset(); setOpen(true); };
  return (
    <section aria-labelledby="reports-title">
      <div className="row-head"><h3 id="reports-title">Reports I sent</h3><button className="primary" onClick={report}>Report a conduct issue</button></div>
      <p className="ui-help">For line managers: report a conduct issue by someone who reports to you. HR decides what happens next; you see only whether it is open or closed.</p>
      {send.isSuccess && <p className="ui-callout info" role="status">Sent to HR.</p>}
      {mine.isPending ? <Loading /> : mine.isError ? <p className="error" role="alert">{errorText(mine.error)}</p> : mine.data.length === 0 ? <EmptyState title="You have not reported anything" /> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Employee</th><th>Sent</th><th>State</th></tr></thead>
          <tbody>{mine.data.map((r) => <tr key={r.id}><td>{r.employee_code} <span className="muted">{r.employee_name}</span></td><td className="ui-num">{r.created_at.slice(0, 10)}</td>
            <td><StatusBadge tone={r.state === "open" ? "warn" : "neutral"}>{humanize(r.state)}</StatusBadge></td></tr>)}</tbody></table></div>
      )}
      <Drawer open={open} title="Report a conduct issue" onClose={() => setOpen(false)}>
        <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); send.mutate(); }}>
          <label>Employee code<input required pattern="EMP-[0-9]{1,6}" placeholder="EMP-012" value={code} onChange={(e) => { send.reset(); setCode(e.target.value); }} /></label>
          <label className="wide">What happened (facts: what, when, where, who saw it)<textarea required rows={6} minLength={20} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)} /></label>
          <div className="buttons wide"><button className="primary" disabled={send.isPending}>Send to HR</button></div>
          {send.isError && <p className="error wide" role="alert">{errorText(send.error)}</p>}
        </form>
      </Drawer>
    </section>
  );
}
