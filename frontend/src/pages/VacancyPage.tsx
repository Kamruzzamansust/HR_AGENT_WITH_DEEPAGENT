import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Me } from "../types";
import VacancyForm from "./VacancyForm";

const STAGES = ["applied", "shortlisted", "interview", "offered", "hired", "declined", "rejected"];

export default function VacancyPage({ user }: { user: Me }) {
  const { code = "" } = useParams();
  const can = (p: string) => user.permissions.includes(p);
  const q = useQuery({ queryKey: ["vacancy", code], queryFn: () => api.vacancy(code) });
  const [editing, setEditing] = useState(false);
  const qc = useQueryClient();
  const screen = useMutation({ mutationFn: () => api.startScreening(code) });
  const batchId = screen.data?.batch_id;
  const running = (status?: string) => status === undefined || status === "queued" || status === "running";
  const progress = useQuery({
    queryKey: ["screening", batchId], queryFn: () => api.screeningBatch(batchId as number), enabled: batchId !== undefined,
    refetchInterval: (query) => (running(query.state.data?.status) ? 3000 : false),
  });
  const done = progress.data?.done;
  useEffect(() => { if (done) qc.invalidateQueries({ queryKey: ["vacancy", code] }); }, [done, code, qc]); // scores appear on the board as they come in

  if (q.isPending) return <div className="page"><p className="muted">Loading…</p></div>;
  if (q.isError) return <div className="page"><p className="error">{errorText(q.error)}</p><Link to="/recruitment">Back</Link></div>;
  const v = q.data;
  return (
    <div className="page">
      <p><Link to="/recruitment">← Recruitment</Link></p>
      <div className="page-head">
        <h2>{v.title} <span className="muted">{v.code}</span></h2>
        <div className="buttons">
          {can("recruit.screen") && <button disabled={screen.isPending || (batchId !== undefined && running(progress.data?.status))} onClick={() => screen.mutate()}>Screen all CVs</button>}
          {can("recruit.manage") && <button onClick={() => setEditing((e) => !e)}>{editing ? "Close" : "Edit vacancy"}</button>}
        </div>
      </div>
      <p className="muted">{[humanize(v.status), v.department, `hiring manager ${v.hiring_manager}`, `${v.openings} opening(s)`, `from ${v.min_experience_years} years`,
        v.salary_min !== undefined ? `pay ${v.salary_min.toLocaleString()}–${v.salary_max?.toLocaleString()}` : ""].filter(Boolean).join(" · ")}</p>
      <p>Skills: {v.required_skills.join(", ")}</p>
      {screen.isError && <p className="error">{errorText(screen.error)}</p>}
      {progress.data && <p role="status">{running(progress.data.status) ? "Screening" : "Screened"} {progress.data.done} of {progress.data.total} CV(s)
        {progress.data.failed > 0 && <span className="error"> · {progress.data.failed} could not be read</span>}</p>}
      {editing && <VacancyForm existing={v} onDone={() => setEditing(false)} />}
      {can("recruit.manage") && v.status === "open" && <AddCandidate code={code} />}
      <p className="muted">The board shows references and screening facts only. Open an application to see who it is. Scores are advisory: people decide.</p>
      <div className="board">
        {STAGES.map((stage) => (
          <section key={stage} className="column" aria-label={humanize(stage)}>
            <h3>{humanize(stage)} <span className="muted">({v.board[stage]?.length ?? 0})</span></h3>
            <ul className="stack">{(v.board[stage] ?? []).map((a) => (
              <li key={a.application_ref} className="card">
                <Link to={`/recruitment/applications/${a.application_ref}`}>{a.application_ref}</Link>
                <span>{a.screened ? `Score ${a.score ?? "—"}` : "Not screened yet"}{a.needs_human_review && <strong className="error"> · needs review</strong>}</span>
                <span className="muted">{a.skills.slice(0, 5).join(", ")}</span>
              </li>
            ))}</ul>
          </section>
        ))}
      </div>
    </div>
  );
}

function AddCandidate({ code }: { code: string }) {
  const qc = useQueryClient();
  const [who, setWho] = useState({ full_name: "", email: "", phone: "", source: "job_board" });
  const [cv, setCv] = useState<File | null>(null);
  const [inputKey, setInputKey] = useState(0);
  const add = useMutation({
    mutationFn: () => api.addCandidate(code, who, cv as File),
    onSuccess: () => { setWho({ ...who, full_name: "", email: "", phone: "" }); setCv(null); setInputKey((k) => k + 1); qc.invalidateQueries({ queryKey: ["vacancy", code] }); },
  });
  return (
    <details className="card">
      <summary>Add a candidate</summary>
      <form className="form" onSubmit={(e) => { e.preventDefault(); if (cv) add.mutate(); }}>
        <label>Full name<input required minLength={2} maxLength={100} value={who.full_name} onChange={(e) => setWho({ ...who, full_name: e.target.value })} /></label>
        <label>Email<input required type="email" maxLength={120} value={who.email} onChange={(e) => setWho({ ...who, email: e.target.value })} /></label>
        <label>Phone<input required minLength={7} maxLength={30} value={who.phone} onChange={(e) => setWho({ ...who, phone: e.target.value })} /></label>
        <label>Source<select value={who.source} onChange={(e) => setWho({ ...who, source: e.target.value })}>
          {["job_board", "referral", "website", "agency", "walk_in", "other"].map((s) => <option key={s} value={s}>{humanize(s)}</option>)}</select></label>
        <label>CV (PDF or Word, up to 5 MB)<input key={inputKey} required type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" onChange={(e) => setCv(e.target.files?.[0] ?? null)} /></label>
        <div className="buttons"><button className="primary" disabled={add.isPending || !cv}>Add</button></div>
        {add.isError && <p className="error wide">{errorText(add.error)}</p>}
        {add.isSuccess && <p className="wide" role="status">Added as {add.data.application_ref}. Use "Screen all CVs" to score it.</p>}
      </form>
    </details>
  );
}
