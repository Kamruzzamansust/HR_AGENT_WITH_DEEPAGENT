import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router-dom";
import * as api from "../api";
import { errorText, isoDay } from "../format";
import type { Me, ReviewForm } from "../types";
import { Manage360 } from "./Feedback360";
import Goals from "./Goals";
import Drawer from "../components/ui/Drawer";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import { Status } from "../components/ui/StatusBadge";
import Steps from "../components/ui/Steps";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

const FLOW = ["self_review", "manager_review", "calibration", "finalized"];
const FLOW_LABELS = ["Goals", "Self review", "Manager review", "Calibration", "Final rating"];
/** Where the form is: goals come first, then the review statuses in order; a finalized form has every step done. */
const flowStep = (f: ReviewForm) => f.status === "finalized" ? FLOW_LABELS.length : FLOW.includes(f.status) ? FLOW.indexOf(f.status) + (f.status === "self_review" && f.goals.length === 0 ? 0 : 1) : -1;

const TABS: Tab[] = [{ id: "review", label: "Review" }, { id: "goals", label: "Goals" }, { id: "360", label: "360 feedback" }];

/** One person's review: for their reviewer (goals and the manager review) or for HR (reading, and the HR manager's final rating). */
export default function ReviewFormPage({ user }: { user: Me }) {
  const id = Number(useParams().id);
  const q = useQuery({ queryKey: ["reviews", "form", id], queryFn: () => api.reviewForm(id) });
  const [tab, setTab] = useTab(TABS.map((t) => t.id));
  const [drawer, setDrawer] = useState<"" | "rate" | "final" | "move">("");
  const [done, setDone] = useState("");
  if (q.isPending) return <div className="page"><Loading /></div>;
  if (q.isError) return <div className="page"><p className="error" role="alert">{errorText(q.error)}</p></div>;
  const f = q.data;
  // the manager writes once the self review is in, or once its deadline has passed without one
  const canRate = f.reviewer && ["open", "calibration"].includes(f.cycle_status) && (f.status === "manager_review" || (f.status === "self_review" && isoDay(new Date()) > f.self_due));
  const hr = user.permissions.includes("performance.cycle_manage") && !f.reviewer;
  const canMove = hr && f.manager_rating == null && ["open", "calibration"].includes(f.cycle_status);
  const current = flowStep(f);
  const finish = (msg: string) => { setDrawer(""); setDone(msg); };
  const openDrawer = (d: typeof drawer) => { setDone(""); setDrawer(d); };
  return (
    <div className="page">
      <PageHeader back={{ to: hr ? "/reviews/cycles" : "/reviews", label: hr ? "Review cycles" : "My review" }} title={f.full_name}
        meta={<><Status value={f.status} /><span className="ui-num">{f.employee_code}</span><span className="ui-num">{f.cycle}</span></>} />
      {current >= 0 && <Steps steps={FLOW_LABELS} current={current} label="Review progress" />}
      {done && <p className="ui-callout info" role="status">{done}</p>}
      <Tabs tabs={TABS} active={tab} onChange={setTab} label="Review sections">
        {tab === "review" && (
          <>
            <section aria-labelledby="self-title">
              <h3 id="self-title">Self review</h3>
              {f.self_submitted_at ? <dl className="facts"><div><dt>Rating</dt><dd className="ui-num">{f.self_rating} / 5</dd></div><div><dt>Comment</dt><dd>{f.self_comment}</dd></div></dl>
                : <p className="ui-help">Not sent yet (due <span className="ui-num">{f.self_due}</span>).</p>}
            </section>
            <section aria-labelledby="mgr-title">
              <div className="row-head"><h3 id="mgr-title">Manager review</h3>
                <span className="buttons">
                  {f.manager_rating == null && canRate && <button className="primary" onClick={() => openDrawer("rate")}>Write the manager review</button>}
                  {canMove && <button onClick={() => openDrawer("move")}>Move to another reviewer</button>}
                </span></div>
              {f.manager_rating != null ? (
                <dl className="facts"><div><dt>Rating</dt><dd className="ui-num">{f.manager_rating} / 5</dd></div><div><dt>KPI achievement</dt><dd className="ui-num">{f.kpi_achievement_pct}%</dd></div>
                  <div><dt>Comment</dt><dd>{f.manager_comment}</dd></div></dl>
              ) : <p className="ui-help">{canRate ? "Not written yet." : `Not written yet${f.reviewer && f.status === "self_review" ? `: you can write it once the self review arrives or after ${f.self_due}` : ""}.`}</p>}
            </section>
            {(f.final_rating != null || f.can_finalize) && (
              <section aria-labelledby="final-title">
                <div className="row-head"><h3 id="final-title">Final rating</h3>
                  {f.can_finalize && <button className="primary" onClick={() => openDrawer("final")}>{f.final_rating != null ? "Change the final rating" : "Set the final rating"}</button>}</div>
                {f.final_rating != null ? (
                  <dl className="facts"><div><dt>Final rating</dt><dd className="ui-num">{f.final_rating} / 5</dd></div>
                    {f.calibration_note && <div><dt>Calibration note</dt><dd>{f.calibration_note}</dd></div>}</dl>
                ) : <p className="ui-help">Not set yet.</p>}
              </section>
            )}
          </>
        )}
        {tab === "goals" && <Goals cycle={f.cycle} goals={f.goals} editable={f.reviewer && f.cycle_status === "open"} employeeCode={f.employee_code} />}
        {tab === "360" && <Manage360 cycle={f.cycle} employeeCode={f.employee_code} canRequest={f.reviewer && f.cycle_status === "open"} />}
      </Tabs>
      {canRate && f.manager_rating == null && (
        <Drawer open={drawer === "rate"} title={`Manager review: ${f.full_name}`} onClose={() => setDrawer("")}>
          <ManagerReview f={f} onSent={() => finish("Manager review sent. The HR manager sets the final rating in calibration.")} />
        </Drawer>
      )}
      {f.can_finalize && (
        <Drawer open={drawer === "final"} title={`Final rating: ${f.full_name}`} onClose={() => setDrawer("")}>
          <Calibrate key={f.form_id} id={f.form_id} managerRating={f.manager_rating ?? null} current={f.final_rating ?? null} currentNote={f.calibration_note ?? ""}
            onSaved={() => finish("Final rating saved.")} />
        </Drawer>
      )}
      {canMove && (
        <Drawer open={drawer === "move"} title="Move to another reviewer" onClose={() => setDrawer("")}>
          <Reassign id={f.form_id} onMoved={(code) => finish(`Review moved to ${code}.`)} />
        </Drawer>
      )}
    </div>
  );
}

function ManagerReview({ f, onSent }: { f: ReviewForm; onSent: () => void }) {
  const qc = useQueryClient();
  const [rating, setRating] = useState(3);
  const [kpi, setKpi] = useState(100);
  const [comment, setComment] = useState("");
  const send = useMutation({ mutationFn: () => api.submitManagerReview(f.form_id, rating, kpi, comment.trim()), onSuccess: () => { qc.invalidateQueries({ queryKey: ["reviews"] }); onSent(); } });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); send.mutate(); }}>
      <label>Rating (1–5)<select value={rating} onChange={(e) => setRating(Number(e.target.value))}>{[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}</select></label>
      <label>KPI achievement (%)<input required type="number" min={0} max={150} value={kpi} onChange={(e) => setKpi(Number(e.target.value) || 0)} /></label>
      <label className="wide">Job-related examples behind the rating<textarea required minLength={20} maxLength={1000} rows={5} value={comment} onChange={(e) => setComment(e.target.value)} /></label>
      <p className="ui-help wide">Sent once. The HR manager sets the final rating in calibration; the person reads your review when the cycle closes.</p>
      <div className="buttons wide"><button className="primary" disabled={send.isPending}>Send the manager review</button></div>
      {send.isError && <p className="error wide" role="alert">{errorText(send.error)}</p>}
    </form>
  );
}

function Calibrate({ id, managerRating, current, currentNote, onSaved }: { id: number; managerRating: number | null; current: number | null; currentNote: string; onSaved: () => void }) {
  const qc = useQueryClient();
  const [rating, setRating] = useState(current ?? managerRating ?? 3);
  const [note, setNote] = useState(currentNote);
  const save = useMutation({ mutationFn: () => api.calibrate(id, rating, note.trim()), onSuccess: () => { qc.invalidateQueries({ queryKey: ["reviews"] }); onSaved(); } });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); save.mutate(); }}>
      <label>Final rating<select value={rating} onChange={(e) => setRating(Number(e.target.value))}>{[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}</select></label>
      <label className="wide">Note{rating !== managerRating ? ` (required: ${managerRating == null ? "nobody else reviews this person" : "differs from the manager's"})` : ""}<input maxLength={300} required={rating !== managerRating} minLength={rating !== managerRating ? 10 : 0}
        value={note} onChange={(e) => setNote(e.target.value)} /></label>
      <div className="buttons wide"><button className="primary" disabled={save.isPending}>Save the final rating</button></div>
      {save.isError && <p className="error wide" role="alert">{errorText(save.error)}</p>}
    </form>
  );
}

function Reassign({ id, onMoved }: { id: number; onMoved: (code: string) => void }) {
  const qc = useQueryClient();
  const [code, setCode] = useState("");
  const go = useMutation({ mutationFn: () => api.setReviewer(id, code.trim().toUpperCase()), onSuccess: () => { onMoved(code.trim().toUpperCase()); setCode(""); qc.invalidateQueries({ queryKey: ["reviews"] }); } });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
      <p className="ui-help wide">Use this when the manager left or changed.</p>
      <label>New reviewer's employee code<input required pattern="EMP-[0-9]{1,6}" placeholder="EMP-012" value={code} onChange={(e) => setCode(e.target.value)} /></label>
      <div className="buttons wide"><button className="primary" disabled={go.isPending}>Move the review</button></div>
      {go.isError && <p className="error wide" role="alert">{errorText(go.error)}</p>}
    </form>
  );
}
