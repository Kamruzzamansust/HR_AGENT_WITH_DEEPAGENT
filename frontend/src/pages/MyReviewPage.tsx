import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { ApiError } from "../api";
import { errorText, humanize } from "../format";
import type { Me, MyReview } from "../types";
import { My360 } from "./Feedback360";
import Goals from "./Goals";

/** The person's own review in a cycle, and the reviews they owe as a manager. */
export default function MyReviewPage({ user }: { user: Me }) {
  const cycles = useQuery({ queryKey: ["reviews", "cycles"], queryFn: api.reviewCycles });
  const [code, setCode] = useState<string | undefined>();
  const mine = useQuery({ queryKey: ["reviews", "me", code], queryFn: () => api.myReview(code), retry: false });
  const visible = (cycles.data ?? []).filter((c) => c.status !== "draft");
  const cycle = code ?? mine.data?.cycle.code ?? visible[0]?.code; // someone with no review of their own may still write reviews

  return (
    <div className="page">
      <h2>My review</h2>
      {visible.length > 0 && (
        <label className="inline">Cycle<select value={cycle ?? ""} onChange={(e) => setCode(e.target.value)}>
          {visible.map((c) => <option key={c.code} value={c.code}>{c.name} ({c.code}, {humanize(c.status)})</option>)}</select></label>
      )}
      {mine.isPending ? <p className="muted">Loading…</p>
        : mine.isError ? <p className={mine.error instanceof ApiError && mine.error.status === 404 ? "muted" : "error"}>{errorText(mine.error)}</p>
        : mine.data ? <Own r={mine.data} /> : <p className="muted">You have no review{code ? " in this cycle" : " yet"}.</p>}
      {cycle && user.permissions.includes("performance.evaluate") && <Team code={cycle} />}
      <History />
    </div>
  );
}

function Own({ r }: { r: MyReview }) {
  const open = r.cycle.status === "open";
  return (
    <>
      <p className="muted">{r.cycle.name}: {r.cycle.period_start} to {r.cycle.period_end}. Self review due {r.cycle.self_due}. Your review is {humanize(r.status).toLowerCase()}.</p>
      <Goals cycle={r.cycle.code} goals={r.goals} editable={open} />
      <My360 cycle={r.cycle.code} />
      <section>
        <h3>Self review</h3>
        {r.self_submitted_at ? (
          <dl className="facts"><div><dt>Your rating</dt><dd>{r.self_rating} / 5</dd></div><div><dt>What you wrote</dt><dd>{r.self_comment}</dd></div></dl>
        ) : open ? <SelfReview code={r.cycle.code} /> : <p className="muted">Not sent.</p>}
      </section>
      {r.final_rating != null && (
        <section>
          <h3>Outcome</h3>
          <dl className="facts">
            <div><dt>Final rating</dt><dd>{r.final_rating} / 5</dd></div>
            {r.kpi_achievement_pct != null && <div><dt>KPI achievement</dt><dd>{r.kpi_achievement_pct}%</dd></div>}
            {r.manager_comment && <div><dt>Your manager's review</dt><dd className="pre">{r.manager_comment}</dd></div>}
            {r.calibration_note && <div><dt>Calibration note</dt><dd>{r.calibration_note}</dd></div>}
          </dl>
        </section>
      )}
    </>
  );
}

function SelfReview({ code }: { code: string }) {
  const qc = useQueryClient();
  const [rating, setRating] = useState(3);
  const [comment, setComment] = useState("");
  const send = useMutation({ mutationFn: () => api.submitSelfReview(code, rating, comment.trim()), onSuccess: () => qc.invalidateQueries({ queryKey: ["reviews"] }) });
  return (
    <form className="form" onSubmit={(e) => { e.preventDefault(); send.mutate(); }}>
      <label>Your rating (1–5)<select value={rating} onChange={(e) => setRating(Number(e.target.value))}>{[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}</select></label>
      <label className="wide">Your work this period<textarea required minLength={20} maxLength={1000} rows={5} value={comment} onChange={(e) => setComment(e.target.value)} /></label>
      <p className="muted wide">You can send it once. Your manager sees it after you send it.</p>
      <div className="buttons"><button className="primary" disabled={send.isPending}>Send self review</button></div>
      {send.isError && <p className="error wide">{errorText(send.error)}</p>}
    </form>
  );
}

function Team({ code }: { code: string }) {
  const q = useQuery({ queryKey: ["reviews", "team", code], queryFn: () => api.teamReviews(code) });
  if (!q.data?.length) return null;
  return (
    <section>
      <h3>Reviews I write</h3>
      <table className="grid"><thead><tr><th>Person</th><th>Status</th><th>Goals</th><th>Self rating</th><th>My rating</th></tr></thead>
        <tbody>{q.data.map((r) => (
          <tr key={r.form_id}><td><Link to={`/reviews/forms/${r.form_id}`}>{r.full_name}</Link> <span className="muted">{r.employee_code}</span></td>
            <td>{humanize(r.status)}</td><td>{r.goals}</td><td>{r.self_rating ?? "—"}</td><td>{r.manager_rating ?? "—"}</td></tr>
        ))}</tbody></table>
    </section>
  );
}

/** Finalized appraisals, including those from before review cycles were kept here. */
function History() {
  const q = useQuery({ queryKey: ["reviews", "history"], queryFn: api.appraisals });
  if (!q.data?.reviews.length) return null;
  return (
    <section>
      <h3>Past appraisals</h3>
      <table className="grid"><thead><tr><th>Cycle</th><th>Rating</th><th>KPI achievement</th><th>Manager's comment</th></tr></thead>
        <tbody>{q.data.reviews.map((r) => (
          <tr key={r.cycle}><td>{r.cycle}</td><td>{r.rating} / 5 <span className="muted">{r.rating_label}</span></td><td>{r.kpi_achievement_pct}%</td><td>{r.manager_comment}</td></tr>
        ))}</tbody></table>
    </section>
  );
}
