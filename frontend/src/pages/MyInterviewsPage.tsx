import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { MyInterview } from "../types";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";

export default function MyInterviewsPage() {
  const q = useQuery({ queryKey: ["my-interviews"], queryFn: api.myInterviews });
  const [open, setOpen] = useState<MyInterview | null>(null);
  const [saved, setSaved] = useState("");
  return (
    <div className="page">
      <PageHeader title="My interviews" description="Interviews you hold for open vacancies. After each one, give a rating and job-related notes." />
      {saved && <p className="ui-callout info" role="status">{saved}</p>}
      {q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p> : q.data.length === 0 ? <EmptyState title="No interviews">Interviews booked with you appear here.</EmptyState> : (
        <div className="table-wrap"><table className="grid">
          <thead><tr><th>When</th><th>Mode</th><th>Application</th><th>Vacancy</th><th>Status</th><th><span className="sr-only">Actions</span></th></tr></thead>
          <tbody>{q.data.map((i) => (
            <tr key={i.id}>
              <td className="ui-num">{i.scheduled_at.replace("T", " ").slice(0, 16)}</td><td>{humanize(i.mode)}</td>
              <td><Link to={`/recruitment/applications/${i.application_ref}`}>{i.application_ref}</Link></td><td>{i.vacancy_title}</td>
              <td><span className="badges"><Status value={i.status} />{i.feedback_due && <StatusBadge tone="warn">Feedback due</StatusBadge>}</span></td>
              <td className="actions">{i.feedback_due && <button className="primary" onClick={() => { setSaved(""); setOpen(i); }} aria-label={`Give feedback on ${i.application_ref}`}>Give feedback</button>}</td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
      <Drawer open={!!open} title={open ? `Feedback on ${open.application_ref}` : ""} onClose={() => setOpen(null)}>
        {open && <Feedback i={open} onSaved={() => { setOpen(null); setSaved(`Feedback on ${open.application_ref} saved.`); }} />}
      </Drawer>
    </div>
  );
}

function Feedback({ i, onSaved }: { i: MyInterview; onSaved: () => void }) {
  const qc = useQueryClient();
  const [rating, setRating] = useState(3);
  const [note, setNote] = useState("");
  const save = useMutation({ mutationFn: () => api.interviewFeedback(i.id, rating, note.trim()), onSuccess: () => { qc.invalidateQueries({ queryKey: ["my-interviews"] }); onSaved(); } });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
      <p className="ui-help">{i.vacancy_title}, <span className="ui-num">{i.scheduled_at.replace("T", " ").slice(0, 16)}</span>, {humanize(i.mode).toLowerCase()}.</p>
      <label>Rating (1 to 5)<select value={rating} onChange={(e) => setRating(Number(e.target.value))}>{[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}</select></label>
      <label>Job-related notes<textarea required minLength={3} maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} /></label>
      <div className="buttons"><button className="primary" disabled={save.isPending}>Save feedback</button></div>
      {save.isError && <p className="error" role="alert">{errorText(save.error)}</p>}
    </form>
  );
}
