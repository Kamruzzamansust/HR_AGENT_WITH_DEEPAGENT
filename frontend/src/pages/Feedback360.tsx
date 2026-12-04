import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";

/** The person's own 360 results: without names, and only once enough colleagues have answered. */
export function My360({ cycle }: { cycle: string }) {
  const r = useQuery({ queryKey: ["360", cycle, "me"], queryFn: () => api.results360(cycle) });
  if (!r.data || r.data.asked === 0) return null;
  return (
    <section>
      <h3>360 feedback</h3>
      {!r.data.visible ? (
        <p className="muted">{r.data.answered} of {r.data.asked} colleagues have answered. You will see the answers, without names, after the review cycle closes, if at least {r.data.min_answers_to_show} have answered.</p>
      ) : <Answers answers={r.data.answers} />}
    </section>
  );
}

/** The reviewer's (or HR's) view: ask colleagues for 360 feedback on the person, and read the answers with names. */
export function Manage360({ cycle, employeeCode, canRequest }: { cycle: string; employeeCode: string; canRequest: boolean }) {
  const qc = useQueryClient();
  const r = useQuery({ queryKey: ["360", cycle, employeeCode], queryFn: () => api.results360(cycle, employeeCode) });
  const [codes, setCodes] = useState("");
  const ask = useMutation({
    mutationFn: () => api.request360(cycle, employeeCode, codes.split(/[\s,]+/).filter(Boolean)),
    onSuccess: () => { setCodes(""); qc.invalidateQueries({ queryKey: ["360", cycle, employeeCode] }); },
  });
  return (
    <section>
      <h3>360 feedback</h3>
      {r.data && <p className="muted">{r.data.answered} of {r.data.asked} answered. The person sees the answers without names after the cycle closes, if {r.data.min_answers_to_show} or more have answered.</p>}
      {r.data && r.data.answers.length > 0 && <Answers answers={r.data.answers} />}
      {canRequest && (
        <form className="inline-form" onSubmit={(e) => { e.preventDefault(); ask.mutate(); }}>
          <label>Ask colleagues (employee codes, up to 5 in all)<input required placeholder="EMP-021, EMP-034" value={codes} onChange={(e) => setCodes(e.target.value)} /></label>
          <button disabled={ask.isPending}>Ask</button>
          {ask.isError && <span className="error"> {errorText(ask.error)}</span>}
          {ask.isSuccess && <span role="status"> Asked {ask.data.asked}.</span>}
        </form>
      )}
    </section>
  );
}

function Answers({ answers }: { answers: { from?: string | null; status?: string | null; strengths: string | null; improve: string | null; rating: number | null }[] }) {
  return (
    <ul className="plain">
      {answers.map((a, i) => (
        <li key={i} className="card">
          {a.from && <p><strong>{a.from}</strong>{a.status && a.status !== "submitted" && <span className="muted"> · {humanize(a.status)}</span>}</p>}
          {a.strengths && <p><strong>Strengths:</strong> {a.strengths}</p>}
          {a.improve && <p><strong>To improve:</strong> {a.improve}</p>}
          {a.rating != null && <p className="muted">Rating {a.rating} / 5</p>}
        </li>
      ))}
    </ul>
  );
}
