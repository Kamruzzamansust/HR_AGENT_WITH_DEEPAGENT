import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";
import PageHeader from "../components/ui/PageHeader";

const TOPICS = ["workload", "management", "pay", "growth", "culture", "tools", "other"];

/** Voluntary, anonymous feedback: stored without who sent it. HR sees only totals for groups of 5 or more. */
export default function FeedbackPage() {
  const [f, setF] = useState({ topic: "workload", rating: 3, comment: "" });
  const send = useMutation({ mutationFn: () => api.submitFeedback(f.topic, f.rating, f.comment.trim()) });
  return (
    <div className="page">
      <PageHeader title="Anonymous feedback" description={<>Your name is not stored with what you send. HR sees only totals for groups of 5 or more people. Do not include names, ids or contact details.</>} />
      {send.isSuccess ? <p className="ui-callout info" role="status">Thank you. Your feedback was recorded anonymously.</p> : (
        <form className="form" onSubmit={(e) => { e.preventDefault(); send.mutate(); }}>
          <label>Topic<select value={f.topic} onChange={(e) => setF({ ...f, topic: e.target.value })}>{TOPICS.map((t) => <option key={t} value={t}>{humanize(t)}</option>)}</select></label>
          <label>How do you feel about it (1 to 5)<select value={f.rating} onChange={(e) => setF({ ...f, rating: Number(e.target.value) })}>{[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}</select></label>
          <label className="wide">Comment (optional)<textarea maxLength={500} rows={3} value={f.comment} onChange={(e) => setF({ ...f, comment: e.target.value })} /></label>
          <div className="buttons wide"><button className="primary" disabled={send.isPending}>Send anonymously</button></div>
          {send.isError && <p className="error wide" role="alert">{errorText(send.error)}</p>}
        </form>
      )}
    </div>
  );
}
