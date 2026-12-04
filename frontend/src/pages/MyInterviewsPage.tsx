import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { MyInterview } from "../types";

export default function MyInterviewsPage() {
  const q = useQuery({ queryKey: ["my-interviews"], queryFn: api.myInterviews });
  return (
    <div className="page">
      <h2>My interviews</h2>
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <p className="muted">No interviews.</p> : (
        <ul className="stack">{q.data.map((i) => <Item key={i.id} i={i} />)}</ul>
      )}
    </div>
  );
}

function Item({ i }: { i: MyInterview }) {
  const qc = useQueryClient();
  const [rating, setRating] = useState(3);
  const [note, setNote] = useState("");
  const save = useMutation({ mutationFn: () => api.interviewFeedback(i.id, rating, note.trim()), onSuccess: () => qc.invalidateQueries({ queryKey: ["my-interviews"] }) });
  return (
    <li className="card">
      <strong>{i.scheduled_at.replace("T", " ").slice(0, 16)} · {humanize(i.mode)} · <Link to={`/recruitment/applications/${i.application_ref}`}>{i.application_ref}</Link> for {i.vacancy_title}</strong>
      <span>{humanize(i.status)}</span>
      {i.feedback_due && (
        <form className="inline-form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
          <label>Rating (1–5)<select value={rating} onChange={(e) => setRating(Number(e.target.value))}>{[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}</select></label>
          <label>Job-related notes<input required minLength={3} maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} /></label>
          <button className="primary" disabled={save.isPending}>Save feedback</button>
        </form>
      )}
      {save.isError && <p className="error">{errorText(save.error)}</p>}
    </li>
  );
}
