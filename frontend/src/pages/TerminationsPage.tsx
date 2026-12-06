import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Me, Termination } from "../types";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import { Status } from "../components/ui/StatusBadge";

/** Termination requests. A line manager asks (from the person's page), HR reviews and forwards or declines, and the HR manager decides on
 *  the Approvals page. The requester can withdraw while it is open. HR sees every request; a manager sees their own. */
export default function TerminationsPage({ user }: { user: Me }) {
  const q = useQuery({ queryKey: ["terminations"], queryFn: api.terminations });
  const hr = user.permissions.includes("lifecycle.propose");
  return (
    <div className="page">
      <PageHeader title="Terminations" description={hr ? "Review each request with the facts. Forwarding sends it to the HR manager to decide; nothing changes until they approve."
        : "Requests you made for your team. To make one, open the person's page."} />
      {q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p> : q.data.length === 0 ? <EmptyState title="No termination requests" /> : (
        <ul className="stack">{q.data.map((t) => <Card key={t.id} t={t} hr={hr} />)}</ul>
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
    <li className="ui-card">
      <div className="title-row">
        <h3>{t.employee_name} <span className="muted">{t.employee_code}</span></h3>
        <Status value={t.status} />
      </div>
      <dl className="facts">
        <div><dt>Reason</dt><dd>{humanize(t.reason)}</dd></div>
        <div><dt>Separation</dt><dd>{humanize(t.separation_type)}</dd></div>
        <div><dt>Last working day</dt><dd className="ui-num">{t.last_working_day}</dd></div>
        <div><dt>Notice</dt><dd>{t.notice === "paid" ? "Paid in lieu" : "Worked"}</dd></div>
        <div><dt>Asked by</dt><dd>{t.requested_by} on <span className="ui-num">{t.created_at.slice(0, 10)}</span></dd></div>
        {t.reviewed_by && <div><dt>Reviewed by</dt><dd>{t.reviewed_by}</dd></div>}
      </dl>
      <p>{t.details}</p>
      {t.hr_note && <p className="ui-help">HR note: {t.hr_note}</p>}
      {hr && !t.mine && t.status === "requested" && (
        <form className="form drawer-form" onSubmit={(e) => e.preventDefault()}>
          <label>HR note (what you checked)<textarea required minLength={5} maxLength={1000} rows={2} value={note} onChange={(e) => setNote(e.target.value)} /></label>
          <div className="buttons">
            <button className="primary" disabled={review.isPending || note.trim().length < 5} onClick={() => review.mutate("forward")}>Forward to the HR manager</button>
            <button disabled={review.isPending || note.trim().length < 5} onClick={() => review.mutate("decline")}>Decline the request</button>
          </div>
        </form>
      )}
      {t.mine && ["requested", "forwarded"].includes(t.status) && (
        <div className="buttons"><button disabled={withdraw.isPending} onClick={() => window.confirm("Withdraw this request?") && withdraw.mutate()}>Withdraw the request</button></div>
      )}
      {err && <p className="error" role="alert">{errorText(err)}</p>}
    </li>
  );
}
