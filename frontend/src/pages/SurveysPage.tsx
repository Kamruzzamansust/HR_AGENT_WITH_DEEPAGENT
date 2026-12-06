import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, isoDay } from "../format";
import type { Me, QuestionKind, QuestionResult, Survey, SurveyIn, SurveyQuestion } from "../types";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";
import Drawer from "../components/ui/Drawer";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

export type Answers = Record<string, number | string>;
const RANGE: Record<"rating" | "enps", [number, number]> = { rating: [1, 5], enps: [0, 10] };
const span = (lo: number, hi: number) => Array.from({ length: hi - lo + 1 }, (_, i) => lo + i);

/** Why the answers cannot be sent yet, or null. Ratings (1-5) and eNPS (0-10) are required; comments are optional, up to 500 characters. */
export function answersProblem(qs: SurveyQuestion[], v: Answers): string | null {
  for (const q of qs) {
    const a = v[q.key];
    if (q.kind === "comment") {
      if (typeof a === "string" && a.trim().length > 500) return `Keep "${q.text}" to 500 characters.`;
    } else if (typeof a !== "number" || !Number.isInteger(a) || a < RANGE[q.kind][0] || a > RANGE[q.kind][1]) return `Answer "${q.text}".`;
  }
  return null;
}

/** What is sent: every rating and eNPS answer, and only the comments that say something (trimmed). */
export const buildAnswers = (qs: SurveyQuestion[], v: Answers): Answers =>
  Object.fromEntries(qs.flatMap((q): [string, number | string][] => {
    const a = v[q.key];
    if (q.kind !== "comment") return a === undefined ? [] : [[q.key, a]];
    const t = typeof a === "string" ? a.trim() : "";
    return t ? [[q.key, t]] : [];
  }));

/** Why a new survey cannot be saved yet, or null: 1 to 20 questions of 5 to 200 characters, at least one that is not a comment. */
export function surveyProblem(qs: SurveyIn["questions"]): string | null {
  if (qs.length < 1 || qs.length > 20) return "Add 1 to 20 questions.";
  if (qs.every((q) => q.kind === "comment")) return "Add at least one rating or eNPS question.";
  if (qs.some((q) => q.text.trim().length < 5 || q.text.trim().length > 200)) return "Each question is 5 to 200 characters.";
  return null;
}

/** Anonymous engagement surveys: everyone answers open ones; HR sees the list and, once closed, the results in groups of 5 or more. */
export default function SurveysPage({ user }: { user: Me }) {
  const manage = user.permissions.includes("survey.manage");
  const tabs: Tab[] = [
    ...(user.permissions.includes("survey.respond") ? [{ id: "open", label: "Open surveys" }] : []),
    ...(user.permissions.includes("survey.read") ? [{ id: "all", label: "All surveys" }] : []),
  ];
  const [tab, setTab] = useTab(tabs.map((t) => t.id));
  const [creating, setCreating] = useState(false);
  const [done, setDone] = useState("");
  const body = tab === "open" ? <OpenSurveys /> : tab === "all" ? <AllSurveys manage={manage} /> : null;
  return (
    <div className="page">
      <PageHeader title="Surveys" description="Anonymous engagement surveys. Results show only after a survey closes, and only for groups of 5 or more."
        actions={manage && <button className="primary" onClick={() => { setDone(""); setCreating(true); }}>New survey</button>} />
      {done && <p className="ui-callout info" role="status">{done}</p>}
      {tabs.length > 1 ? <Tabs tabs={tabs} active={tab} onChange={setTab} label="Survey lists">{body}</Tabs> : body}
      {manage && (
        <Drawer open={creating} title="New survey" onClose={() => setCreating(false)}>
          <NewSurvey onSaved={() => { setCreating(false); setDone("Survey saved as a draft. Open it from All surveys when it is ready."); if (tabs.some((t) => t.id === "all")) setTab("all"); }} />
        </Drawer>
      )}
    </div>
  );
}

function OpenSurveys() {
  const q = useQuery({ queryKey: ["surveys", "open"], queryFn: api.openSurveys });
  return (
    <section aria-labelledby="open-title">
      <h3 id="open-title" className="sr-only">Open surveys</h3>
      <p className="ui-callout info">Anonymous: your answers are stored without your name or employee id. Do not name people.</p>
      {q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p> : q.data.length === 0 ? <EmptyState title="No open surveys">Surveys open to you appear here.</EmptyState> : (
        <ul className="stack">{q.data.map((s) => (
          <li key={s.id} className="ui-card">
            <span className="title-row"><h4>{s.title}</h4>{s.answered && <StatusBadge tone="good">Answered</StatusBadge>}</span>
            <span className="ui-help ui-num">Closes {s.closes_on}</span>
            {s.intro && <p>{s.intro}</p>}
            {s.answered ? <p role="status">Answered, thank you.</p> : <AnswerForm s={s} />}
          </li>
        ))}</ul>
      )}
    </section>
  );
}

function AnswerForm({ s }: { s: Survey }) {
  const qc = useQueryClient();
  const [v, setV] = useState<Answers>({});
  const problem = answersProblem(s.questions, v);
  const send = useMutation({ mutationFn: () => api.respondSurvey(s.id, buildAnswers(s.questions, v)), onSuccess: () => qc.invalidateQueries({ queryKey: ["surveys"] }) });
  const pick = (key: string, n: number) => setV({ ...v, [key]: n });
  return (
    <form className="form" onSubmit={(e) => { e.preventDefault(); if (!problem) send.mutate(); }}>
      {s.questions.map((q) => q.kind === "comment" ? (
        <label key={q.key} className="wide">{q.text} (optional)<textarea rows={3} maxLength={500} value={(v[q.key] as string) ?? ""} onChange={(e) => setV({ ...v, [q.key]: e.target.value })} /></label>
      ) : (
        <fieldset key={q.key} className="wide"><legend>{q.text}</legend>
          {q.kind === "rating" ? (
            <div className="buttons">{span(1, 5).map((n) => (
              <label key={n} className="check"><input type="radio" name={`s${s.id}-${q.key}`} checked={v[q.key] === n} onChange={() => pick(q.key, n)} /> {n}</label>
            ))}</div>
          ) : (
            <div className="buttons">{span(0, 10).map((n) => (
              <button key={n} type="button" aria-pressed={v[q.key] === n} className={v[q.key] === n ? "primary" : ""} onClick={() => pick(q.key, n)}>{n}</button>
            ))}</div>
          )}
          <span className="ui-help">{q.kind === "rating" ? "1 = strongly disagree, 5 = strongly agree" : "0 = not at all likely, 10 = extremely likely"}</span>
        </fieldset>
      ))}
      <div className="buttons wide"><button className="primary" disabled={!!problem || send.isPending}>Send my answers</button></div>
      {problem && <p className="ui-help wide">{problem}</p>}
      {send.isError && <p className="error wide" role="alert">{errorText(send.error)}</p>}
    </form>
  );
}

function AllSurveys({ manage }: { manage: boolean }) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["surveys", "all"], queryFn: api.surveys });
  const [shown, setShown] = useState<number | null>(null);
  const state = useMutation({ mutationFn: ({ id, what }: { id: number; what: "open" | "close" }) => api.setSurveyState(id, what), onSuccess: () => qc.invalidateQueries({ queryKey: ["surveys"] }) });
  return (
    <section aria-labelledby="all-title">
      <h3 id="all-title" className="sr-only">All surveys</h3>
      {state.isError && <p className="error" role="alert">{errorText(state.error)}</p>}
      {q.isPending ? <Loading /> : q.isError ? <p className="error" role="alert">{errorText(q.error)}</p> : q.data.length === 0 ? <EmptyState title="No surveys yet" /> : (
        <div className="table-wrap"><table className="grid"><thead><tr><th>Title</th><th>Status</th><th>Opened</th><th>Closes</th><th className="num">Responses</th><th><span className="sr-only">Actions</span></th></tr></thead>
          <tbody>{q.data.map((s) => (
            <tr key={s.id}><td>{s.title}</td><td><Status value={s.status} /></td><td className="ui-num">{s.opens_on ?? "—"}</td><td className="ui-num">{s.closes_on}</td>
              <td className="num">{s.status === "draft" ? "—" : s.responses ?? <span className="muted">Under 5</span>}</td>
              <td className="actions">
                {manage && s.status === "draft" && <button disabled={state.isPending} onClick={() => window.confirm(`Open "${s.title}" to everyone now? The questions cannot change after that.`) && state.mutate({ id: s.id, what: "open" })}>Open to everyone</button>}
                {manage && s.status === "open" && <button disabled={state.isPending} onClick={() => window.confirm(`Close "${s.title}" now? No more answers are taken.`) && state.mutate({ id: s.id, what: "close" })}>Close the survey</button>}
                {s.status === "closed" && <button aria-expanded={shown === s.id} onClick={() => setShown(shown === s.id ? null : s.id)}>{shown === s.id ? "Hide results" : "Show results"}</button>}
              </td></tr>
          ))}</tbody></table></div>
      )}
      {shown !== null && <Results id={shown} />}
    </section>
  );
}

function Results({ id }: { id: number }) {
  const q = useQuery({ queryKey: ["surveys", "results", id], queryFn: () => api.surveyResults(id) });
  if (q.isPending) return <Loading />;
  if (q.isError) return <p className="error" role="alert">{errorText(q.error)}</p>;
  const r = q.data;
  return (
    <section className="ui-card" aria-labelledby="results-title">
      <h3 id="results-title">{r.title}: results</h3>
      {!r.shown ? <p className="ui-help">{r.reason ?? "Not shown: fewer than 5 responses."}</p> : <>
        <p className="ui-help"><span className="ui-num">{r.responses}</span> responses. {r.note}</p>
        <QuestionResults qs={r.questions} />
        {r.departments.map((d) => (
          <section key={d.department}><h4 className="title-row">{d.department} <span className="muted ui-num">{d.responses} responses</span></h4><QuestionResults qs={d.questions} /></section>
        ))}
      </>}
    </section>
  );
}

function QuestionResults({ qs }: { qs: QuestionResult[] }) {
  return (
    <ul className="stack">{qs.map((q) => (
      <li key={q.key}>
        <strong>{q.text}</strong>
        {!q.shown ? <p className="muted">Not shown: fewer than 5.</p> : q.kind === "rating" ? <>
          <p>Average {q.average} of 5 <span className="muted">({q.responses} answers)</span></p>
          {(q.counts ?? []).map((n, i) => (
            <div key={i} className="bar-row"><span>{i + 1}</span><div><div className="bar" style={{ width: `${q.responses ? (100 * n) / q.responses : 0}%` }} /></div><span className="ui-num">{n}</span></div>
          ))}
        </> : q.kind === "enps" ? (
          <p>eNPS {q.enps} <span className="muted">({q.responses} answers): promoters {q.promoters_pct}%, passives {q.passives_pct}%, detractors {q.detractors_pct}%</span></p>
        ) : <>
          <p>Average tone {q.average_sentiment} <span className="muted">({q.responses} comments; -3 negative to 3 positive)</span></p>
          {q.common_words && q.common_words.length > 0
            ? <p className="muted">Common words: {q.common_words.map(([w, n]) => `${w} (${n})`).join(", ")}</p>
            : <EmptyState title="No word used by 5 or more people" />}
        </>}
      </li>
    ))}</ul>
  );
}

const KINDS: QuestionKind[] = ["rating", "enps", "comment"];
const KIND_LABEL: Record<QuestionKind, string> = { rating: "Rating 1-5", enps: "eNPS 0-10", comment: "Comment" };

function NewSurvey({ onSaved }: { onSaved: () => void }) {
  const qc = useQueryClient();
  const blank = (): SurveyIn => ({ title: "", intro: "", questions: [{ kind: "rating", text: "" }], closes_on: "" });
  const [f, setF] = useState<SurveyIn>(blank);
  const problem = surveyProblem(f.questions);
  const save = useMutation({
    mutationFn: () => api.createSurvey({ ...f, title: f.title.trim(), intro: f.intro.trim(), questions: f.questions.map((q) => ({ ...q, text: q.text.trim() })) }),
    onSuccess: () => { setF(blank()); qc.invalidateQueries({ queryKey: ["surveys"] }); onSaved(); },
  });
  const setQ = (i: number, patch: Partial<SurveyIn["questions"][number]>) => setF({ ...f, questions: f.questions.map((q, j) => (j === i ? { ...q, ...patch } : q)) });
  return (
      <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); if (!problem) save.mutate(); }}>
        <label className="wide">Title<input required minLength={3} maxLength={120} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></label>
        <label className="wide">Introduction (optional)<textarea rows={3} maxLength={1000} value={f.intro} onChange={(e) => setF({ ...f, intro: e.target.value })} /></label>
        <label>Closes on<input required type="date" min={isoDay(new Date())} value={f.closes_on} onChange={(e) => setF({ ...f, closes_on: e.target.value })} /></label>
        <fieldset className="wide"><legend>Questions (up to 20)</legend>
          {f.questions.map((q, i) => (
            <div key={i} className="inline-form">
              <label>Kind<select value={q.kind} onChange={(e) => setQ(i, { kind: e.target.value as QuestionKind })}>{KINDS.map((k) => <option key={k} value={k}>{KIND_LABEL[k]}</option>)}</select></label>
              <label>Question<input required minLength={5} maxLength={200} value={q.text} onChange={(e) => setQ(i, { text: e.target.value })} /></label>
              <button type="button" aria-label={`Remove question ${i + 1}`} disabled={f.questions.length === 1} onClick={() => setF({ ...f, questions: f.questions.filter((_, j) => j !== i) })}>Remove</button>
            </div>
          ))}
          <button type="button" disabled={f.questions.length >= 20} onClick={() => setF({ ...f, questions: [...f.questions, { kind: "rating", text: "" }] })}>Add a question</button>
        </fieldset>
        <p className="ui-help wide">It is saved as a draft; open it from the list. Results show only after it closes, and only for groups of 5 or more.</p>
        <div className="buttons wide"><button className="primary" disabled={!!problem || save.isPending}>Save draft</button></div>
        {problem && <p className="ui-help wide">{problem}</p>}
        {save.isError && <p className="error wide" role="alert">{errorText(save.error)}</p>}
      </form>
  );
}
