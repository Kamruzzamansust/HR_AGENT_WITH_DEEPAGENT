import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Me, Termination } from "../types";

/** Termination requests. A line manager asks (from the person's page), HR reviews and forwards or declines, and the HR manager decides on
 *  the Approvals page. The requester can withdraw while it is open. HR sees every request; a manager sees their own. */
export default function TerminationsPage({ user }: { user: Me }) {
  const q = useQuery({ queryKey: ["terminations"], queryFn: api.terminations });
  const hr = user.permissions.includes("lifecycle.propose");
  return (
    <div className="page">
      <h2>Terminations</h2>
      <p className="muted">{hr ? "Review each request with the facts. Forwarding sends it to the HR manager to decide; nothing changes until they approve."
        : "Requests you made for your team. To make one, open the person's page."}</p>
      {q.isPending ? <p className="muted">Loading…</p> : q.isError ? <p className="error">{errorText(q.error)}</p> : q.data.length === 0 ? <p className="muted">No requests.</p> : (
        <ul className="cards">{q.data.map((t) => <Card key={t.id} t={t} hr={hr} />)}</ul>
      )}
    </div>
  );
}

function Card({ t, hr }: { t: Termination; hr: boolean }) {
  const qc = useQueryClient();
  const [note, setNote] = useState("");
  const done = () => ["terminations", "approvals", "dashboard"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
  const review = useMutation({ mutationFn: (d: "forward" | "decline") => api.reviewTermination(t.id, d, note.trim()), onSuccess: done });
  const withdraw = useMutation({ mutationFn: () => api.withdrawTermination(t.id), onSuccess: done });
  const err = review.error ?? withdraw.error;
  return (
    <li className="card">
      <p><strong>{t.employee_code}</strong> {t.employee_name} · {humanize(t.reason)} ({humanize(t.separation_type)}) · last day {t.last_working_day} · notice {t.notice === "paid" ? "paid in lieu" : "worked"}</p>
      <p>{t.details}</p>
      <p className="muted">Asked by {t.requested_by} on {t.created_at.slice(0, 10)} · {humanize(t.status)}{t.reviewed_by && ` by ${t.reviewed_by}`}</p>
      {t.hr_note && <p className="muted">HR note: {t.hr_note}</p>}
      {hr && !t.mine && t.status === "requested" && (
        <form className="form" onSubmit={(e) => e.preventDefault()}>
          <label className="wide">HR note (what you checked)<textarea required minLength={5} maxLength={1000} rows={2} value={note} onChange={(e) => setNote(e.target.value)} /></label>
          <div className="buttons">
            <button className="primary" disabled={review.isPending || note.trim().length < 5} onClick={() => review.mutate("forward")}>Forward to the HR manager</button>
            <button disabled={review.isPending || note.trim().length < 5} onClick={() => review.mutate("decline")}>Decline</button>
          </div>
        </form>
      )}
      {t.mine && ["requested", "forwarded"].includes(t.status) && (
        <button disabled={withdraw.isPending} onClick={() => window.confirm("Withdraw this request?") && withdraw.mutate()}>Withdraw</button>
      )}
      {err && <p className="error">{errorText(err)}</p>}
    </li>
  );
}
