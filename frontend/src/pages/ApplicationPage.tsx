import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { CandidateView, Me, OfferTerms } from "../types";
import OfferSection, { OfferTermsFields } from "./OfferSection";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

const at = (iso: string) => iso.replace("T", " ").slice(0, 16);

export default function ApplicationPage({ user }: { user: Me }) {
  const { ref = "" } = useParams();
  const can = (p: string) => user.permissions.includes(p);
  const qc = useQueryClient();
  const app = useQuery({ queryKey: ["application", ref], queryFn: () => api.application(ref) });
  const who = useQuery({ queryKey: ["candidate", ref], queryFn: () => api.candidate(ref) });
  const refresh = () => ["application", "candidate", "vacancy", "approvals"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
  const short = useMutation({ mutationFn: (on: boolean) => api.shortlist(ref, on), onSuccess: refresh });
  const cv = useMutation({ mutationFn: () => api.downloadProtected(api.cvPath(ref), `${ref}-cv`) });
  const [drawer, setDrawer] = useState<"schedule" | "decide" | null>(null);
  const [note, setNote] = useState("");
  const tabs: Tab[] = [
    { id: "screening", label: "Screening" },
    ...(who.isError ? [] : [{ id: "interviews", label: "Interviews" }]),
    ...(can("recruit.manage") ? [{ id: "offer", label: "Offer" }] : []),
  ];
  const [tab, setTab] = useTab(tabs.map((t) => t.id));

  if (app.isPending) return <div className="page"><Loading /></div>;
  if (app.isError) return <div className="page"><PageHeader back={{ to: "/recruitment", label: "Recruitment" }} title="Application" /><p className="error" role="alert">{errorText(app.error)}</p></div>;
  const a = app.data;
  const done = (msg: string) => { setDrawer(null); setNote(msg); refresh(); };
  const open = (d: "schedule" | "decide") => { setNote(""); setDrawer(d); };
  const canShortlist = can("recruit.shortlist") && ["applied", "shortlisted"].includes(a.status);
  const canSchedule = can("recruit.schedule") && ["shortlisted", "interview"].includes(a.status);
  const canPropose = can("recruit.propose_decision") && ["applied", "shortlisted", "interview"].includes(a.status);
  return (
    <div className="page">
      <PageHeader back={{ to: `/recruitment/${a.vacancy}`, label: a.vacancy_title }} title={who.data?.full_name ?? a.application_ref}
        meta={<><Status value={a.status} /><span className="ui-num">{a.application_ref}</span></>} actions={<>
          {who.data?.has_cv && <button disabled={cv.isPending} onClick={() => cv.mutate()}>Download CV</button>}
          {canShortlist && <button disabled={short.isPending} onClick={() => short.mutate(a.status === "applied")}>{a.status === "applied" ? "Shortlist" : "Remove from shortlist"}</button>}
          {canSchedule && <button onClick={() => open("schedule")}>Book an interview</button>}
          {canPropose && <button className="primary" onClick={() => open("decide")}>Propose a decision</button>}
        </>} />
      {who.data && (
        <dl className="facts">
          <div><dt>Email</dt><dd>{who.data.email}</dd></div>
          <div><dt>Phone</dt><dd className="ui-num">{who.data.phone}</dd></div>
          <div><dt>Source</dt><dd>{humanize(who.data.source)}</dd></div>
        </dl>
      )}
      {note && <p className="ui-callout info" role="status">{note}</p>}
      {cv.isError && <p className="error" role="alert">{errorText(cv.error)}</p>}
      {short.isError && <p className="error" role="alert">{errorText(short.error)}</p>}
      <Drawer open={drawer === "schedule"} title="Book an interview" onClose={() => setDrawer(null)}>
        <Schedule refKey={ref} onDone={done} />
      </Drawer>
      <Drawer open={drawer === "decide"} title="Propose a decision" onClose={() => setDrawer(null)}>
        <Decision refKey={ref} vacancyCode={a.vacancy} status={a.status} onDone={done} />
      </Drawer>
      <Tabs tabs={tabs} active={tab} onChange={setTab} label="Application sections">
        {tab === "screening" && (
          <section>
            <div className="title-row"><h3>Screening</h3><StatusBadge>Advisory</StatusBadge></div>
            {a.screened ? (
              <dl className="facts">
                <div><dt>Match score</dt><dd className="ui-num">{a.score ?? "Not given"}</dd></div>
                <div><dt>Years of experience</dt><dd className="ui-num">{a.years ?? "Not found"}</dd></div>
                <div><dt>Degree</dt><dd>{a.degree ?? "Not found"}</dd></div>
                <div><dt>Skills found</dt><dd>{a.skills.join(", ") || "None"}</dd></div>
                <div><dt>Missing skills</dt><dd>{a.missing_skills.join(", ") || "None"}</dd></div>
              </dl>
            ) : <EmptyState title="Not screened yet">Screening runs from the vacancy page with "Screen all CVs".</EmptyState>}
            {a.needs_human_review && <p className="ui-callout bad" role="alert">Needs a person to read the CV: {a.flags.map(humanize).join(", ")}. The score may be unreliable.</p>}
            {a.summary && <p>{a.summary}</p>}
            <p className="ui-help">{a.advisory}</p>
          </section>
        )}
        {tab === "interviews" && (who.isPending ? <Loading /> : who.data && <Interviews data={who.data} canSeeTranscripts={can("recruit.read_all")} />)}
        {tab === "offer" && <OfferSection refKey={ref} canHire={can("employee.create")} />}
      </Tabs>
    </div>
  );
}

function Interviews({ data, canSeeTranscripts }: { data: CandidateView; canSeeTranscripts: boolean }) {
  const [open, setOpen] = useState<number | null>(null);
  const t = useQuery({ queryKey: ["transcript", open], queryFn: () => api.transcript(open as number), enabled: open !== null });
  if (!data.interviews.length && !data.ai_interviews.length) return <EmptyState title="No interviews yet">Booked interviews and AI interview invitations appear here.</EmptyState>;
  return (
    <section>
      <h3>Interviews</h3>
      <ul className="stack">
        {data.interviews.map((i) => (
          <li key={`h${i.id}`} className="card">
            <div className="title-row"><strong className="ui-num">{at(i.scheduled_at)}</strong><Status value={i.status} /></div>
            <span>{humanize(i.mode)} with {i.interviewer}</span>
            {i.rating !== null && <span><span className="ui-num">Rating {i.rating}/5</span>: {i.feedback}</span>}
          </li>
        ))}
        {data.ai_interviews.map((i) => (
          <li key={`a${i.id}`} className="card">
            <div className="title-row"><strong>AI interview <span className="ui-num">{at(i.scheduled_at)}</span></strong><Status value={i.status} />
              {i.end_reason && <span className="muted">{humanize(i.end_reason)}</span>}</div>
            {i.invite_status && <span>Invitation email: <Status value={i.invite_status} /></span>}
            {canSeeTranscripts && i.status !== "invited" && (
              <div className="buttons"><button aria-expanded={open === i.id} onClick={() => setOpen(open === i.id ? null : i.id)}>{open === i.id ? "Hide transcript" : "Read transcript"}</button></div>
            )}
            {open === i.id && (t.isPending ? <Loading /> : t.isError ? <p className="error" role="alert">{errorText(t.error)}</p> : (
              <ol className="transcript">{t.data.turns.map((x) => <li key={x.seq} className={x.speaker}><b>{x.speaker === "agent" ? "Interviewer" : "Candidate"}:</b> {x.text}</li>)}</ol>
            ))}
          </li>
        ))}
      </ul>
      <p className="ui-help">The AI interviewer asks fixed questions and decides nothing. Read the transcript and judge for yourself.</p>
    </section>
  );
}

function Schedule({ refKey, onDone }: { refKey: string; onDone: (msg: string) => void }) {
  const [start, setStart] = useState("");
  const [mode, setMode] = useState("online");
  const human = useMutation({ mutationFn: () => api.scheduleInterview(refKey, start, mode), onSuccess: () => onDone("Interview booked with the hiring manager.") });
  const ai = useMutation({ mutationFn: () => api.inviteAiInterview(refKey, start), onSuccess: () => onDone("Invitation queued: the candidate gets a personal link by email.") });
  const err = human.error ?? ai.error;
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); ai.reset(); human.mutate(); }}>
      <label>Start (working day, 09:00 to 17:00)<input required type="datetime-local" value={start} onChange={(e) => setStart(e.target.value)} /></label>
      <label>Mode<select value={mode} onChange={(e) => setMode(e.target.value)}><option value="online">Online</option><option value="onsite">On site</option></select></label>
      <div className="buttons wide">
        <button className="primary" disabled={!start || human.isPending}>Book with the hiring manager</button>
        <button type="button" disabled={!start || ai.isPending} onClick={() => { human.reset(); ai.mutate(); }}>Email an AI interview link instead</button>
      </div>
      {err && <p className="error wide" role="alert">{errorText(err)}</p>}
    </form>
  );
}

function Decision({ refKey, vacancyCode, status, onDone }: { refKey: string; vacancyCode: string; status: string; onDone: (msg: string) => void }) {
  const [chosen, setDecision] = useState("offer");
  const decision = status === "applied" ? "reject" : chosen; // an application not yet shortlisted can only be rejected
  const [reason, setReason] = useState("");
  const [terms, setTerms] = useState<OfferTerms>({ designation_id: 0, monthly_gross: 0, start_date: "", probation_months: 3 });
  const go = useMutation({
    mutationFn: () => api.proposeDecision(refKey, decision, reason.trim(), decision === "offer" ? terms : undefined),
    onSuccess: (r) => onDone(`Request #${r.approval_id} is waiting for the HR manager. Nothing changes until it is approved.`),
  });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
      <label>Decision<select value={decision} onChange={(e) => setDecision(e.target.value)}>
        {status !== "applied" && <option value="offer">Offer</option>}<option value="reject">Reject</option></select></label>
      <label className="wide">Job-related reason<input required minLength={3} maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} /></label>
      {decision === "offer" && <OfferTermsFields vacancyCode={vacancyCode} terms={terms} onChange={setTerms} />}
      {decision === "offer" && <p className="ui-help wide">When the HR manager approves, the offer letter is emailed to the candidate with a personal link to accept or decline.</p>}
      <div className="buttons"><button className="primary" disabled={go.isPending || go.isSuccess}>Send to the HR manager</button></div>
      {go.isError && <p className="error wide" role="alert">{errorText(go.error)}</p>}
    </form>
  );
}
