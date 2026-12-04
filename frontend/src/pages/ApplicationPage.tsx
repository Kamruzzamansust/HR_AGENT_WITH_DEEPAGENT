import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { CandidateView, Me, OfferTerms } from "../types";
import OfferSection, { OfferTermsFields } from "./OfferSection";

export default function ApplicationPage({ user }: { user: Me }) {
  const { ref = "" } = useParams();
  const can = (p: string) => user.permissions.includes(p);
  const qc = useQueryClient();
  const app = useQuery({ queryKey: ["application", ref], queryFn: () => api.application(ref) });
  const who = useQuery({ queryKey: ["candidate", ref], queryFn: () => api.candidate(ref) });
  const refresh = () => ["application", "candidate", "vacancy", "approvals"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
  const short = useMutation({ mutationFn: (on: boolean) => api.shortlist(ref, on), onSuccess: refresh });
  const cv = useMutation({ mutationFn: () => api.downloadProtected(api.cvPath(ref), `${ref}-cv`) });

  if (app.isPending) return <div className="page"><p className="muted">Loading…</p></div>;
  if (app.isError) return <div className="page"><p className="error">{errorText(app.error)}</p></div>;
  const a = app.data;
  return (
    <div className="page">
      <p><Link to={`/recruitment/${a.vacancy}`}>← {a.vacancy_title}</Link></p>
      <h2>{who.data?.full_name ?? a.application_ref} <span className="muted">{a.application_ref} · {humanize(a.status)}</span></h2>
      {who.data && (
        <p>{who.data.email} · {who.data.phone} · {humanize(who.data.source)}
          {who.data.has_cv && <> · <button disabled={cv.isPending} onClick={() => cv.mutate()}>Download CV</button></>}</p>
      )}
      {cv.isError && <p className="error">{errorText(cv.error)}</p>}
      <section>
        <h3>Screening (advisory)</h3>
        {a.screened ? (
          <dl className="facts">
            <div><dt>Match score</dt><dd>{a.score ?? "—"}</dd></div>
            <div><dt>Years of experience</dt><dd>{a.years ?? "—"}</dd></div>
            <div><dt>Degree</dt><dd>{a.degree ?? "—"}</dd></div>
            <div><dt>Skills found</dt><dd>{a.skills.join(", ") || "—"}</dd></div>
            <div><dt>Missing skills</dt><dd>{a.missing_skills.join(", ") || "None"}</dd></div>
          </dl>
        ) : <p className="muted">Not screened yet.</p>}
        {a.needs_human_review && <p className="error">Needs a person to read the CV: {a.flags.map(humanize).join(", ")}. The score may be unreliable.</p>}
        {a.summary && <p>{a.summary}</p>}
        <p className="muted">{a.advisory}</p>
      </section>
      {can("recruit.shortlist") && ["applied", "shortlisted"].includes(a.status) && (
        <p><button disabled={short.isPending} onClick={() => short.mutate(a.status === "applied")}>{a.status === "applied" ? "Shortlist" : "Remove from shortlist"}</button>
          {short.isError && <span className="error"> {errorText(short.error)}</span>}</p>
      )}
      {who.data && <Interviews data={who.data} canSeeTranscripts={can("recruit.read_all")} />}
      {can("recruit.schedule") && ["shortlisted", "interview"].includes(a.status) && <Schedule refKey={ref} onDone={refresh} />}
      {can("recruit.propose_decision") && ["applied", "shortlisted", "interview"].includes(a.status) && <Decision refKey={ref} vacancyCode={a.vacancy} status={a.status} onDone={refresh} />}
      {can("recruit.manage") && <OfferSection refKey={ref} canHire={can("employee.create")} />}
    </div>
  );
}

function Interviews({ data, canSeeTranscripts }: { data: CandidateView; canSeeTranscripts: boolean }) {
  const [open, setOpen] = useState<number | null>(null);
  const t = useQuery({ queryKey: ["transcript", open], queryFn: () => api.transcript(open as number), enabled: open !== null });
  if (!data.interviews.length && !data.ai_interviews.length) return null;
  return (
    <section>
      <h3>Interviews</h3>
      <ul className="stack">
        {data.interviews.map((i) => (
          <li key={`h${i.id}`} className="card">
            <strong>{i.scheduled_at.replace("T", " ").slice(0, 16)} · {humanize(i.mode)} with {i.interviewer} · {humanize(i.status)}</strong>
            {i.rating !== null && <span>Rating {i.rating}/5: {i.feedback}</span>}
          </li>
        ))}
        {data.ai_interviews.map((i) => (
          <li key={`a${i.id}`} className="card">
            <strong>AI interview {i.scheduled_at.replace("T", " ").slice(0, 16)} · {humanize(i.status)}{i.end_reason ? ` (${humanize(i.end_reason)})` : ""}</strong>
            {i.invite_status && <span className={i.invite_status === "failed" ? "error" : "muted"}>Invitation email: {humanize(i.invite_status)}</span>}
            {canSeeTranscripts && i.status !== "invited" && (
              <button onClick={() => setOpen(open === i.id ? null : i.id)}>{open === i.id ? "Hide transcript" : "Read transcript"}</button>
            )}
            {open === i.id && (t.isPending ? <p className="muted">Loading…</p> : t.isError ? <p className="error">{errorText(t.error)}</p> : (
              <ol className="transcript">{t.data.turns.map((x) => <li key={x.seq} className={x.speaker}><b>{x.speaker === "agent" ? "Interviewer" : "Candidate"}:</b> {x.text}</li>)}</ol>
            ))}
          </li>
        ))}
      </ul>
      <p className="muted">The AI interviewer asks fixed questions and decides nothing. Read the transcript and judge for yourself.</p>
    </section>
  );
}

function Schedule({ refKey, onDone }: { refKey: string; onDone: () => void }) {
  const [start, setStart] = useState("");
  const [mode, setMode] = useState("online");
  const human = useMutation({ mutationFn: () => api.scheduleInterview(refKey, start, mode), onSuccess: onDone });
  const ai = useMutation({ mutationFn: () => api.inviteAiInterview(refKey, start), onSuccess: onDone });
  const err = human.error ?? ai.error;
  return (
    <section>
      <h3>Interview</h3>
      <form className="form" onSubmit={(e) => { e.preventDefault(); ai.reset(); human.mutate(); }}>
        <label>Start (working day, 09:00–17:00)<input required type="datetime-local" value={start} onChange={(e) => setStart(e.target.value)} /></label>
        <label>Mode<select value={mode} onChange={(e) => setMode(e.target.value)}><option value="online">Online</option><option value="onsite">On site</option></select></label>
        <div className="buttons wide">
          <button className="primary" disabled={!start || human.isPending}>Book with the hiring manager</button>
          <button type="button" disabled={!start || ai.isPending} onClick={() => { human.reset(); ai.mutate(); }}>Email an AI interview link instead</button>
        </div>
        {err && <p className="error wide">{errorText(err)}</p>}
        {(human.isSuccess || ai.isSuccess) && <p className="wide" role="status">{human.isSuccess ? "Booked." : "Invitation queued: the candidate gets a personal link by email."}</p>}
      </form>
    </section>
  );
}

function Decision({ refKey, vacancyCode, status, onDone }: { refKey: string; vacancyCode: string; status: string; onDone: () => void }) {
  const [chosen, setDecision] = useState("offer");
  const decision = status === "applied" ? "reject" : chosen; // an application not yet shortlisted can only be rejected
  const [reason, setReason] = useState("");
  const [terms, setTerms] = useState<OfferTerms>({ designation_id: 0, monthly_gross: 0, start_date: "", probation_months: 3 });
  const go = useMutation({ mutationFn: () => api.proposeDecision(refKey, decision, reason.trim(), decision === "offer" ? terms : undefined), onSuccess: onDone });
  return (
    <section>
      <h3>Propose a decision</h3>
      <form className="form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
        <label>Decision<select value={decision} onChange={(e) => setDecision(e.target.value)}>
          {status !== "applied" && <option value="offer">Offer</option>}<option value="reject">Reject</option></select></label>
        <label className="wide">Job-related reason<input required minLength={3} maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} /></label>
        {decision === "offer" && <OfferTermsFields vacancyCode={vacancyCode} terms={terms} onChange={setTerms} />}
        {decision === "offer" && <p className="muted wide">When the HR manager approves, the offer letter is emailed to the candidate with a personal link to accept or decline.</p>}
        <div className="buttons"><button disabled={go.isPending || go.isSuccess}>Send to the HR manager</button></div>
        {go.isError && <p className="error wide">{errorText(go.error)}</p>}
        {go.isSuccess && <p className="wide" role="status">Request #{go.data.approval_id} is waiting for the HR manager. Nothing changes until it is approved.</p>}
      </form>
    </section>
  );
}
