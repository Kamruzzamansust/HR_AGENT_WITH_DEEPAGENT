import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText } from "../format";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import { Status } from "../components/ui/StatusBadge";

/** The person's own 360 results: without names, and only once enough colleagues have answered. */
export function My360({ cycle }: { cycle: string }) {
  const r = useQuery({ queryKey: ["360", cycle, "me"], queryFn: () => api.results360(cycle) });
  if (!r.data || r.data.asked === 0) return null;
  return (
    <section aria-labelledby="my360-title">
      <h3 id="my360-title">360 feedback</h3>
      {!r.data.visible ? (
        <p className="ui-help"><span className="ui-num">{r.data.answered} of {r.data.asked}</span> colleagues have answered. You will see the answers, without names, after the review cycle closes, if at least {r.data.min_answers_to_show} have answered.</p>
      ) : <Answers answers={r.data.answers} />}
    </section>
  );
}

/** The reviewer's (or HR's) view: ask colleagues for 360 feedback on the person, and read the answers with names. */
export function Manage360({ cycle, employeeCode, canRequest }: { cycle: string; employeeCode: string; canRequest: boolean }) {
  const qc = useQueryClient();
  const r = useQuery({ queryKey: ["360", cycle, employeeCode], queryFn: () => api.results360(cycle, employeeCode) });
  const [codes, setCodes] = useState("");
  const [asking, setAsking] = useState(false);
  const ask = useMutation({
    mutationFn: () => api.request360(cycle, employeeCode, codes.split(/[\s,]+/).filter(Boolean)),
    onSuccess: () => { setCodes(""); setAsking(false); qc.invalidateQueries({ queryKey: ["360", cycle, employeeCode] }); },
  });
  return (
    <section aria-labelledby="m360-title">
      <div className="row-head"><h3 id="m360-title">360 feedback</h3>
        {canRequest && <button onClick={() => { ask.reset(); setAsking(true); }}>Ask colleagues</button>}</div>
      {ask.isSuccess && <p className="ui-callout info" role="status">Asked {ask.data.asked}.</p>}
      {r.isError && <p className="error" role="alert">{errorText(r.error)}</p>}
      {r.data && <p className="ui-help"><span className="ui-num">{r.data.answered} of {r.data.asked}</span> answered. The person sees the answers without names after the cycle closes, if {r.data.min_answers_to_show} or more have answered.</p>}
      {r.data && (r.data.answers.length > 0 ? <Answers answers={r.data.answers} /> : <EmptyState title="No answers yet" />)}
      {canRequest && (
        <Drawer open={asking} title="Ask colleagues for 360 feedback" onClose={() => setAsking(false)}>
          <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); ask.mutate(); }}>
            <label className="wide">Employee codes (up to 5 in all)<input required placeholder="EMP-021, EMP-034" value={codes} onChange={(e) => setCodes(e.target.value)} /></label>
            <div className="buttons wide"><button className="primary" disabled={ask.isPending}>Ask for feedback</button></div>
            {ask.isError && <p className="error wide" role="alert">{errorText(ask.error)}</p>}
          </form>
        </Drawer>
      )}
    </section>
  );
}

function Answers({ answers }: { answers: { from?: string | null; status?: string | null; strengths: string | null; improve: string | null; rating: number | null }[] }) {
  return (
    <ul className="stack">
      {answers.map((a, i) => (
        <li key={i} className="ui-card">
          {a.from && <div className="title-row"><strong>{a.from}</strong>{a.status && a.status !== "submitted" && <Status value={a.status} />}</div>}
          {a.strengths && <p><strong>Strengths:</strong> {a.strengths}</p>}
          {a.improve && <p><strong>To improve:</strong> {a.improve}</p>}
          {a.rating != null && <p className="ui-help ui-num">Rating {a.rating} / 5</p>}
        </li>
      ))}
    </ul>
  );
}
