import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api";
import { ApiError } from "../api";
import { errorText, humanize } from "../format";
import type { Me, MyReview } from "../types";
import { My360 } from "./Feedback360";
import Goals from "./Goals";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import { Status } from "../components/ui/StatusBadge";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

/** The person's own review in a cycle, and the reviews they owe as a manager. */
export default function MyReviewPage({ user }: { user: Me }) {
  const cycles = useQuery({ queryKey: ["reviews", "cycles"], queryFn: api.reviewCycles });
  const [code, setCode] = useState<string | undefined>();
  const mine = useQuery({ queryKey: ["reviews", "me", code], queryFn: () => api.myReview(code), retry: false });
  const visible = (cycles.data ?? []).filter((c) => c.status !== "draft");
  const cycle = code ?? mine.data?.cycle.code ?? visible[0]?.code; // someone with no review of their own may still write reviews
  const evaluator = user.permissions.includes("performance.evaluate");
  const tabs: Tab[] = [{ id: "mine", label: "My review" }, ...(cycle && evaluator ? [{ id: "team", label: "Reviews I write" }] : []), { id: "history", label: "Past appraisals" }];
  const [tab, setTab] = useTab(tabs.map((t) => t.id));

  return (
    <div className="page">
      <PageHeader title="My review" description="Set your goals, send your self review and read the outcome when the cycle closes." />
      {visible.length > 0 && tab !== "history" && (
        <div className="ui-toolbar">
          <label>Cycle<select value={cycle ?? ""} onChange={(e) => setCode(e.target.value)}>
            {visible.map((c) => <option key={c.code} value={c.code}>{c.name} ({c.code}, {humanize(c.status)})</option>)}</select></label>
        </div>
      )}
      <Tabs tabs={tabs} active={tab} onChange={setTab} label="Review sections">
        {tab === "mine" && (mine.isPending ? <Loading />
          : mine.isError ? (mine.error instanceof ApiError && mine.error.status === 404 ? <EmptyState title={`You have no review${code ? " in this cycle" : " yet"}`}>{errorText(mine.error)}</EmptyState>
            : <p className="error" role="alert">{errorText(mine.error)}</p>)
          : mine.data ? <Own r={mine.data} /> : <EmptyState title={`You have no review${code ? " in this cycle" : " yet"}`} />)}
        {tab === "team" && cycle && <Team code={cycle} />}
        {tab === "history" && <History />}
      </Tabs>
    </div>
  );
}

function Own({ r }: { r: MyReview }) {
  const open = r.cycle.status === "open";
  const [writing, setWriting] = useState(false);
  const [sent, setSent] = useState(false);
  return (
    <>
      <div className="title-row"><h3>{r.cycle.name}</h3><Status value={r.status} /></div>
      <p className="ui-help ui-num">Period {r.cycle.period_start} to {r.cycle.period_end}. Self review due {r.cycle.self_due}.</p>
      {sent && <p className="ui-callout info" role="status">Self review sent. Your manager can read it now.</p>}
      <Goals cycle={r.cycle.code} goals={r.goals} editable={open} />
      <My360 cycle={r.cycle.code} />
      <section aria-labelledby="self-title">
        <div className="row-head"><h3 id="self-title">Self review</h3>
          {!r.self_submitted_at && open && <button className="primary" onClick={() => setWriting(true)}>Write my self review</button>}</div>
        {r.self_submitted_at ? (
          <dl className="facts"><div><dt>Your rating</dt><dd className="ui-num">{r.self_rating} / 5</dd></div><div><dt>What you wrote</dt><dd>{r.self_comment}</dd></div></dl>
        ) : <p className="ui-help">{open ? `Not sent yet. Due ${r.cycle.self_due}.` : "Not sent."}</p>}
      </section>
      {r.final_rating != null && (
        <section aria-labelledby="outcome-title">
          <h3 id="outcome-title">Outcome</h3>
          <dl className="facts">
            <div><dt>Final rating</dt><dd className="ui-num">{r.final_rating} / 5</dd></div>
            {r.kpi_achievement_pct != null && <div><dt>KPI achievement</dt><dd className="ui-num">{r.kpi_achievement_pct}%</dd></div>}
            {r.manager_comment && <div><dt>Your manager's review</dt><dd className="pre">{r.manager_comment}</dd></div>}
            {r.calibration_note && <div><dt>Calibration note</dt><dd>{r.calibration_note}</dd></div>}
          </dl>
        </section>
      )}
      {open && !r.self_submitted_at && (
        <Drawer open={writing} title="Self review" onClose={() => setWriting(false)}>
          <SelfReview code={r.cycle.code} onSent={() => { setWriting(false); setSent(true); }} />
        </Drawer>
      )}
    </>
  );
}

function SelfReview({ code, onSent }: { code: string; onSent: () => void }) {
  const qc = useQueryClient();
  const [rating, setRating] = useState(3);
  const [comment, setComment] = useState("");
  const send = useMutation({ mutationFn: () => api.submitSelfReview(code, rating, comment.trim()), onSuccess: () => { qc.invalidateQueries({ queryKey: ["reviews"] }); onSent(); } });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); send.mutate(); }}>
      <label>Your rating (1–5)<select value={rating} onChange={(e) => setRating(Number(e.target.value))}>{[1, 2, 3, 4, 5].map((n) => <option key={n}>{n}</option>)}</select></label>
      <label className="wide">Your work this period<textarea required minLength={20} maxLength={1000} rows={5} value={comment} onChange={(e) => setComment(e.target.value)} /></label>
      <p className="ui-help wide">You can send it once. Your manager sees it after you send it.</p>
      <div className="buttons wide"><button className="primary" disabled={send.isPending}>Send my self review</button></div>
      {send.isError && <p className="error wide" role="alert">{errorText(send.error)}</p>}
    </form>
  );
}

function Team({ code }: { code: string }) {
  const q = useQuery({ queryKey: ["reviews", "team", code], queryFn: () => api.teamReviews(code) });
  if (q.isPending) return <Loading />;
  if (q.isError) return <p className="error" role="alert">{errorText(q.error)}</p>;
  if (!q.data.length) return <EmptyState title="No reviews to write in this cycle" />;
  return (
    <div className="table-wrap"><table className="grid"><thead><tr><th>Person</th><th>Status</th><th className="num">Goals</th><th className="num">Self rating</th><th className="num">My rating</th></tr></thead>
      <tbody>{q.data.map((r) => (
        <tr key={r.form_id}><td><Link to={`/reviews/forms/${r.form_id}`}>{r.full_name}</Link> <span className="muted ui-num">{r.employee_code}</span></td>
          <td><Status value={r.status} /></td><td className="num">{r.goals}</td><td className="num">{r.self_rating ?? "—"}</td><td className="num">{r.manager_rating ?? "—"}</td></tr>
      ))}</tbody></table></div>
  );
}

/** Finalized appraisals, including those from before review cycles were kept here. */
function History() {
  const q = useQuery({ queryKey: ["reviews", "history"], queryFn: api.appraisals });
  if (q.isPending) return <Loading />;
  if (q.isError) return <p className="error" role="alert">{errorText(q.error)}</p>;
  if (!q.data.reviews.length) return <EmptyState title="No past appraisals" />;
  return (
    <div className="table-wrap"><table className="grid"><thead><tr><th>Cycle</th><th className="num">Rating</th><th>Rating label</th><th className="num">KPI achievement</th><th>Manager's comment</th></tr></thead>
      <tbody>{q.data.reviews.map((r) => (
        <tr key={r.cycle}><td>{r.cycle}</td><td className="num">{r.rating} / 5</td><td>{r.rating_label}</td><td className="num">{r.kpi_achievement_pct}%</td><td>{r.manager_comment}</td></tr>
      ))}</tbody></table></div>
  );
}
