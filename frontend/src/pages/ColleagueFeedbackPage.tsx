import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { FeedbackNote, Pending360 } from "../types";

/** Attributed feedback between colleagues (recognition or a suggestion), and the 360 requests waiting for your answer.
 * Not the anonymous feedback form: everything here shows who wrote it. */
export default function ColleagueFeedbackPage() {
  const received = useQuery({ queryKey: ["feedback-notes", "received"], queryFn: () => api.feedbackReceived() });
  const given = useQuery({ queryKey: ["feedback-notes", "given"], queryFn: api.feedbackGiven });
  const pending = useQuery({ queryKey: ["360", "pending"], queryFn: api.pending360 });
  return (
    <div className="page">
      <h2>Feedback to colleagues</h2>
      <p className="muted">Feedback here carries your name. The person and their manager can read it. For anonymous feedback about the company, use Anonymous feedback.</p>
      {pending.data && pending.data.length > 0 && (
        <section>
          <h3>360 feedback asked of you</h3>
          {pending.data.map((r) => <Answer360 key={r.request_id} r={r} />)}
        </section>
      )}
      <Give />
      <Notes title="Received" notes={received.data} who={(n) => n.from} />
      <Notes title="Given" notes={given.data} who={(n) => n.to && `to ${n.to}`} />
    </div>
  );
}

function Give() {
  const qc = useQueryClient();
  const [f, setF] = useState({ code: "", kind: "recognition", text: "" });
  const go = useMutation({
    mutationFn: () => api.giveFeedback(f.code.trim().toUpperCase(), f.kind, f.text.trim()),
    onSuccess: () => { setF({ ...f, code: "", text: "" }); qc.invalidateQueries({ queryKey: ["feedback-notes"] }); },
  });
  return (
    <section>
      <h3>Give feedback</h3>
      <form className="form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
        <label>Colleague's employee code<input required pattern="EMP-[0-9]{1,6}" placeholder="EMP-021" value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} /></label>
        <label>Kind<select value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}><option value="recognition">Recognition</option><option value="suggestion">Suggestion</option></select></label>
        <label className="wide">Feedback<textarea required minLength={3} maxLength={500} rows={3} value={f.text} onChange={(e) => setF({ ...f, text: e.target.value })} /></label>
        <div className="buttons"><button className="primary" disabled={go.isPending}>Send</button></div>
        {go.isError && <p className="error wide">{errorText(go.error)}</p>}
        {go.isSuccess && <p className="wide" role="status">Sent.</p>}
      </form>
    </section>
  );
}

function Notes({ title, notes, who }: { title: string; notes?: FeedbackNote[]; who: (n: FeedbackNote) => string | null | undefined }) {
  return (
    <section>
      <h3>{title}</h3>
      {!notes ? <p className="muted">Loading…</p> : notes.length === 0 ? <p className="muted">Nothing yet.</p> : (
        <ul className="plain">{notes.map((n) => (
          <li key={n.at + n.text.slice(0, 20)}><strong>{humanize(n.kind)}</strong> {n.text} <span className="muted">· {who(n)}, {n.at.slice(0, 10)}</span></li>
        ))}</ul>
      )}
    </section>
  );
}

function Answer360({ r }: { r: Pending360 }) {
  const qc = useQueryClient();
  const [f, setF] = useState({ strengths: "", improve: "", rating: "" });
  const go = useMutation({
    mutationFn: (decline: boolean) => api.answer360(r.request_id, { strengths: f.strengths.trim(), improve: f.improve.trim(), rating: f.rating ? Number(f.rating) : null, decline }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["360"] }),
  });
  return (
    <details className="card">
      <summary>{r.about} <span className="muted">({r.about_code}) · {r.cycle_name}</span></summary>
      <form className="form" onSubmit={(e) => { e.preventDefault(); go.mutate(false); }}>
        <p className="muted wide">Their manager and HR see your answer with your name. {r.about} sees it without your name, together with the others.</p>
        <label className="wide">What they do well<textarea required minLength={3} maxLength={1000} rows={3} value={f.strengths} onChange={(e) => setF({ ...f, strengths: e.target.value })} /></label>
        <label className="wide">What they could do better<textarea required minLength={3} maxLength={1000} rows={3} value={f.improve} onChange={(e) => setF({ ...f, improve: e.target.value })} /></label>
        <label>Overall (optional)<select value={f.rating} onChange={(e) => setF({ ...f, rating: e.target.value })}>
          <option value="">No rating</option>{[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}</select></label>
        <div className="buttons"><button className="primary" disabled={go.isPending}>Send</button>
          <button type="button" disabled={go.isPending} onClick={() => window.confirm("Decline to answer?") && go.mutate(true)}>Decline</button></div>
        {go.isError && <p className="error wide">{errorText(go.error)}</p>}
      </form>
    </details>
  );
}
