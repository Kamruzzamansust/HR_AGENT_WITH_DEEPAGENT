import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { GrievanceFile, Me } from "../types";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";

/** The officer's confidential case file. Notes are stored encrypted and shown only to the assigned officer and the HR manager. */
export default function GrievanceCasePage({ user }: { user: Me }) {
  const { code = "" } = useParams();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["grievances", "file", code], queryFn: () => api.grievanceFile(code) });
  const refresh = () => qc.invalidateQueries({ queryKey: ["grievances"] });
  const ack = useMutation({ mutationFn: () => api.acknowledgeGrievance(code), onSuccess: refresh });
  const move = useMutation({ mutationFn: (s: "in_review" | "resolved") => api.grievanceStatus(code, s), onSuccess: refresh });
  if (q.isPending) return <div className="page"><Loading /></div>;
  if (q.isError) return <div className="page"><PageHeader back={{ to: "/grievances", label: "Grievances" }} title="Grievance case" /><p className="error" role="alert">{errorText(q.error)}</p></div>;
  const g = q.data;
  return (
    <div className="page">
      <PageHeader back={{ to: "/grievances", label: "Grievances" }} title={<span className="ui-num">{g.case_code}</span>}
        meta={<><Status value={g.status} /><StatusBadge tone={g.severity === "high" || g.severity === "critical" ? "bad" : "neutral"}>{humanize(g.severity)} severity</StatusBadge><span>{g.category}</span></>} />
      <dl className="facts">
        <div><dt>Raised by</dt><dd>{g.employee_name} ({g.employee_code}){g.department ? `, ${g.department}` : ""}</dd></div>
        <div><dt>Raised on</dt><dd className="ui-num">{g.created_at.slice(0, 10)}</dd></div>
        <div><dt>Officer</dt><dd>{g.officer}</dd></div>
        <div><dt>Acknowledgement</dt><dd><span className="badges">{g.acknowledged ? <StatusBadge tone="good">Done</StatusBadge> : <span className="ui-num">Due {g.acknowledge_by}</span>}{g.acknowledge_overdue && <StatusBadge tone="bad">Overdue</StatusBadge>}</span></dd></div>
      </dl>
      {g.status !== "resolved" && (
        <section aria-labelledby="next-title" className="ui-card">
        <h3 id="next-title">Next step</h3>
        <div className="buttons">
          {!g.acknowledged && <button className="primary" disabled={ack.isPending} onClick={() => { move.reset(); ack.mutate(); }}>Acknowledge</button>}
          {g.status === "open" && g.acknowledged && <button disabled={move.isPending} onClick={() => { ack.reset(); move.mutate("in_review"); }}>Mark in review</button>}
          <button disabled={move.isPending} onClick={() => { ack.reset(); if (window.confirm("Mark this case resolved? The person is notified.")) move.mutate("resolved"); }}>Mark resolved</button>
        </div>
        </section>
      )}
      {(ack.error ?? move.error) && <p className="error" role="alert">{errorText(ack.error ?? move.error)}</p>}
      <Notes g={g} />
      {user.permissions.includes("grievance.read_all") && g.status !== "resolved" && <Reassign code={g.case_code} exclude={[g.employee_code ?? "", g.officer_code]} />}
    </div>
  );
}

function Notes({ g }: { g: GrievanceFile }) {
  const qc = useQueryClient();
  const [body, setBody] = useState("");
  const add = useMutation({ mutationFn: () => api.grievanceNote(g.case_code, body.trim()), onSuccess: () => { setBody(""); qc.invalidateQueries({ queryKey: ["grievances", "file"] }); } });
  return (
    <section aria-labelledby="notes-title">
      <h3 id="notes-title">Case file (confidential)</h3>
      {g.notes.length === 0 ? <EmptyState title="No notes yet" /> : (
        <ol className="timeline">{g.notes.map((n, i) => <li key={i}><span className="muted ui-num">{n.at.replace("T", " ").slice(0, 16)}</span><strong>{n.author}</strong><span className="pre">{n.body}</span></li>)}</ol>
      )}
      <form className="form" onSubmit={(e) => { e.preventDefault(); add.mutate(); }}>
        <label className="wide">Add a note<textarea required minLength={3} maxLength={4000} rows={4} value={body} onChange={(e) => setBody(e.target.value)} /></label>
        <p className="ui-help wide">Notes cannot be edited or deleted. Record facts, steps taken and outcomes.</p>
        <div className="buttons wide"><button className="primary" disabled={add.isPending || body.trim().length < 3}>Add the note</button></div>
        {add.isError && <p className="error wide" role="alert">{errorText(add.error)}</p>}
      </form>
    </section>
  );
}

function Reassign({ code, exclude }: { code: string; exclude: string[] }) {
  const qc = useQueryClient();
  const officers = useQuery({ queryKey: ["grievances", "officers"], queryFn: api.grievanceOfficers });
  const [to, setTo] = useState("");
  const go = useMutation({ mutationFn: () => api.reassignGrievance(code, to), onSuccess: () => qc.invalidateQueries({ queryKey: ["grievances"] }) });
  return (
    <section aria-labelledby="reassign-title">
    <h3 id="reassign-title">Officer</h3>
    <form className="inline-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
      <label>Move to another officer<select required value={to} onChange={(e) => setTo(e.target.value)}>
        <option value="">Choose…</option>{officers.data?.filter((o) => !exclude.includes(o.employee_code)).map((o) => <option key={o.employee_code} value={o.employee_code}>{o.full_name}</option>)}</select></label>
      <button disabled={go.isPending}>Move the case</button>
    </form>
    {go.isError && <p className="error" role="alert">{errorText(go.error)}</p>}
    {go.isSuccess && <p className="ui-callout info" role="status">Case moved to the new officer.</p>}
    </section>
  );
}
