import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Me } from "../types";
import VacancyForm from "./VacancyForm";
import Drawer from "../components/ui/Drawer";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";

const STAGES = ["applied", "shortlisted", "interview", "offered", "hired", "declined", "rejected"];

export default function VacancyPage({ user }: { user: Me }) {
  const { code = "" } = useParams();
  const can = (p: string) => user.permissions.includes(p);
  const q = useQuery({ queryKey: ["vacancy", code], queryFn: () => api.vacancy(code) });
  const [drawer, setDrawer] = useState<"edit" | "add" | null>(null);
  const [note, setNote] = useState("");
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

  const back = { to: "/recruitment", label: "Recruitment" };
  if (q.isPending) return <div className="page"><Loading /></div>;
  if (q.isError) return <div className="page"><PageHeader back={back} title="Vacancy" /><p className="error" role="alert">{errorText(q.error)}</p></div>;
  const v = q.data;
  const open = (d: "edit" | "add") => { setNote(""); setDrawer(d); };
  const p = progress.data;
  return (
    <div className="page">
      <PageHeader back={back} title={v.title} meta={<><Status value={v.status} /><span className="ui-num">{v.code}</span></>} actions={<>
          {can("recruit.screen") && <button disabled={screen.isPending || (batchId !== undefined && running(p?.status))} onClick={() => screen.mutate()}>Screen all CVs</button>}
          {can("recruit.manage") && <button onClick={() => open("edit")}>Edit vacancy</button>}
          {can("recruit.manage") && v.status === "open" && <button className="primary" onClick={() => open("add")}>Add a candidate</button>}
        </>} />
      <dl className="facts">
        <div><dt>Department</dt><dd>{v.department}</dd></div>
        <div><dt>Hiring manager</dt><dd>{v.hiring_manager}</dd></div>
        <div><dt>Openings</dt><dd className="ui-num">{v.openings}</dd></div>
        <div><dt>Experience</dt><dd className="ui-num">From {v.min_experience_years} years</dd></div>
        {v.salary_min !== undefined && <div><dt>Pay (gross, BDT)</dt><dd className="ui-num">{v.salary_min.toLocaleString()} to {v.salary_max?.toLocaleString()}</dd></div>}
        <div><dt>Skills</dt><dd>{v.required_skills.join(", ")}</dd></div>
      </dl>
      {note && <p className="ui-callout info" role="status">{note}</p>}
      {screen.isError && <p className="error" role="alert">{errorText(screen.error)}</p>}
      {p && <p className="ui-callout info ui-num" role="status">{running(p.status) ? "Screening" : "Screened"} {p.done} of {p.total} CV(s).
        {p.failed > 0 && <> <StatusBadge tone="bad">{p.failed} could not be read</StatusBadge></>}</p>}
      <Drawer open={drawer === "edit"} title="Edit vacancy" onClose={() => setDrawer(null)}>
        <VacancyForm existing={v} onDone={() => setDrawer(null)} onSaved={() => setNote("Vacancy saved.")} />
      </Drawer>
      <Drawer open={drawer === "add"} title="Add a candidate" onClose={() => setDrawer(null)}>
        <AddCandidate code={code} onAdded={(ref) => { setDrawer(null); setNote(`Added as ${ref}. Use "Screen all CVs" to score it.`); }} />
      </Drawer>
      <p className="ui-help">The board shows references and screening facts only. Open an application to see who it is. Scores are advisory: people decide.</p>
      <div className="board">
        {STAGES.map((stage) => (
          <section key={stage} className="column" aria-label={humanize(stage)}>
            <h3>{humanize(stage)} <span className="muted ui-num">({v.board[stage]?.length ?? 0})</span></h3>
            <ul className="stack">{(v.board[stage] ?? []).map((a) => (
              <li key={a.application_ref} className="card">
                <Link to={`/recruitment/applications/${a.application_ref}`}>{a.application_ref}</Link>
                <span className="ui-num">{a.screened ? `Score ${a.score ?? "not given"}` : "Not screened yet"}</span>
                {a.needs_human_review && <span><StatusBadge tone="warn">Needs review</StatusBadge></span>}
                <span className="muted">{a.skills.slice(0, 5).join(", ")}</span>
              </li>
            ))}</ul>
          </section>
        ))}
      </div>
    </div>
  );
}

function AddCandidate({ code, onAdded }: { code: string; onAdded: (ref: string) => void }) {
  const qc = useQueryClient();
  const [who, setWho] = useState({ full_name: "", email: "", phone: "", source: "job_board" });
  const [cv, setCv] = useState<File | null>(null);
  const add = useMutation({
    mutationFn: () => api.addCandidate(code, who, cv as File),
    onSuccess: (r) => { qc.invalidateQueries({ queryKey: ["vacancy", code] }); onAdded(r.application_ref); },
  });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); if (cv) add.mutate(); }}>
      <label>Full name<input required minLength={2} maxLength={100} value={who.full_name} onChange={(e) => setWho({ ...who, full_name: e.target.value })} /></label>
      <label>Email<input required type="email" maxLength={120} value={who.email} onChange={(e) => setWho({ ...who, email: e.target.value })} /></label>
      <label>Phone<input required minLength={7} maxLength={30} value={who.phone} onChange={(e) => setWho({ ...who, phone: e.target.value })} /></label>
      <label>Source<select value={who.source} onChange={(e) => setWho({ ...who, source: e.target.value })}>
        {["job_board", "referral", "website", "agency", "walk_in", "other"].map((s) => <option key={s} value={s}>{humanize(s)}</option>)}</select></label>
      <label>CV (PDF or Word, up to 5 MB)<input required type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" onChange={(e) => setCv(e.target.files?.[0] ?? null)} /></label>
      <div className="buttons"><button className="primary" disabled={add.isPending || !cv}>Add the candidate</button></div>
      {add.isError && <p className="error wide" role="alert">{errorText(add.error)}</p>}
    </form>
  );
}
