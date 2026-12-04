import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize, isoDay } from "../format";
import type { Me, ReviewForm } from "../types";
import { Manage360 } from "./Feedback360";
import Goals from "./Goals";

/** One person's review: for their reviewer (goals and the manager review) or for HR (reading, and the HR manager's final rating). */
export default function ReviewFormPage({ user }: { user: Me }) {
  const id = Number(useParams().id);
  const q = useQuery({ queryKey: ["reviews", "form", id], queryFn: () => api.reviewForm(id) });
  if (q.isPending) return <div className="page"><p className="muted">Loading…</p></div>;
  if (q.isError) return <div className="page"><p className="error">{errorText(q.error)}</p></div>;
  const f = q.data;
  // the manager writes once the self review is in, or once its deadline has passed without one
  const canRate = f.reviewer && ["open", "calibration"].includes(f.cycle_status) && (f.status === "manager_review" || (f.status === "self_review" && isoDay(new Date()) > f.self_due));
  const hr = user.permissions.includes("performance.cycle_manage") && !f.reviewer;
  return (
    <div className="page">
      <p><Link to={hr ? "/reviews/cycles" : "/reviews"}>← {hr ? "Review cycles" : "My review"}</Link></p>
      <h2>{f.full_name} <span className="muted">{f.employee_code} · {f.cycle} · {humanize(f.status)}</span></h2>
      <Goals cycle={f.cycle} goals={f.goals} editable={f.reviewer && f.cycle_status === "open"} employeeCode={f.employee_code} />
      <Manage360 cycle={f.cycle} employeeCode={f.employee_code} canRequest={f.reviewer && f.cycle_status === "open"} />
      <section>
        <h3>Self review</h3>
        {f.self_submitted_at ? <dl className="facts"><div><dt>Rating</dt><dd>{f.self_rating} / 5</dd></div><div><dt>Comment</dt><dd>{f.self_comment}</dd></div></dl>
          : <p className="muted">Not sent yet (due {f.self_due}).</p>}
      </section>
      <section>
        <h3>Manager review</h3>
        {f.manager_rating != null ? (
          <dl className="facts"><div><dt>Rating</dt><dd>{f.manager_rating} / 5</dd></div><div><dt>KPI achievement</dt><dd>{f.kpi_achievement_pct}%</dd></div>
            <div><dt>Comment</dt><dd>{f.manager_comment}</dd></div></dl>
        ) : canRate ? <ManagerReview f={f} /> : <p className="muted">Not written yet{f.reviewer && f.status === "self_review" ? `: you can write it once the self review arrives or after ${f.self_due}` : ""}.</p>}
        {hr && f.manager_rating == null && ["open", "calibration"].includes(f.cycle_status) && <Reassign id={f.form_id} />}
      </section>
      {(f.final_rating != null || f.can_finalize) && (
        <section>
          <h3>Final rating</h3>
          {f.final_rating != null && <p>{f.final_rating} / 5{f.calibration_note ? ` · ${f.calibration_note}` : ""}</p>}
          {f.can_finalize && <Calibrate key={f.form_id} id={f.form_id} managerRating={f.manager_rating ?? null} current={f.final_rating ?? null} currentNote={f.calibration_note ?? ""} />}
        </section>
      )}
    </div>
  );
}

function ManagerReview({ f }: { f: ReviewForm }) {
  const qc = useQueryClient();
  const [rating, setRating] = useState(3);
  const [kpi, setKpi] = useState(100);
  const [comment, setComment] = useState("");
  const send = useMutation({ mutationFn: () => api.submitManagerReview(f.form_id, rating, kpi, comment.trim()), onSuccess: () => qc.invalidateQueries({ queryKey: ["reviews"] }) });
  return (
    <form className="form" onSubmit={(e) => { e.preventDefault(); send.mutate(); }}>
      <label>Rating (1–5)<select value={rating} onChange={(e) => setRating(Number(e.target.value))}>{[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}</select></label>
      <label>KPI achievement (%)<input required type="number" min={0} max={150} value={kpi} onChange={(e) => setKpi(Number(e.target.value) || 0)} /></label>
      <label className="wide">Job-related examples behind the rating<textarea required minLength={20} maxLength={1000} rows={5} value={comment} onChange={(e) => setComment(e.target.value)} /></label>
      <p className="muted wide">Sent once. The HR manager sets the final rating in calibration; the person reads your review when the cycle closes.</p>
      <div className="buttons"><button className="primary" disabled={send.isPending}>Send review</button></div>
      {send.isError && <p className="error wide">{errorText(send.error)}</p>}
    </form>
  );
}

function Calibrate({ id, managerRating, current, currentNote }: { id: number; managerRating: number | null; current: number | null; currentNote: string }) {
  const qc = useQueryClient();
  const [rating, setRating] = useState(current ?? managerRating ?? 3);
  const [note, setNote] = useState(currentNote);
  const save = useMutation({ mutationFn: () => api.calibrate(id, rating, note.trim()), onSuccess: () => qc.invalidateQueries({ queryKey: ["reviews"] }) });
  return (
    <form className="inline-form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
      <label>Final rating<select value={rating} onChange={(e) => setRating(Number(e.target.value))}>{[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}</select></label>
      <label>Note{rating !== managerRating ? ` (required: ${managerRating == null ? "nobody else reviews this person" : "differs from the manager's"})` : ""}<input maxLength={300} required={rating !== managerRating} minLength={rating !== managerRating ? 10 : 0}
        value={note} onChange={(e) => setNote(e.target.value)} /></label>
      <button className="primary" disabled={save.isPending}>Save final rating</button>
      {save.isError && <p className="error">{errorText(save.error)}</p>}
      {save.isSuccess && <span role="status"> Saved.</span>}
    </form>
  );
}

function Reassign({ id }: { id: number }) {
  const qc = useQueryClient();
  const [code, setCode] = useState("");
  const go = useMutation({ mutationFn: () => api.setReviewer(id, code.trim().toUpperCase()), onSuccess: () => { setCode(""); qc.invalidateQueries({ queryKey: ["reviews"] }); } });
  return (
    <form className="inline-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
      <label>Move to another reviewer (the manager left or changed)<input required pattern="EMP-[0-9]{1,6}" placeholder="EMP-012" value={code} onChange={(e) => setCode(e.target.value)} /></label>
      <button disabled={go.isPending}>Move</button>
      {go.isError && <p className="error">{errorText(go.error)}</p>}
      {go.isSuccess && <span role="status"> Moved.</span>}
    </form>
  );
}
