import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { FeedbackNote, Pending360 } from "../types";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge from "../components/ui/StatusBadge";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

/** Attributed feedback between colleagues (recognition or a suggestion), and the 360 requests waiting for your answer.
 * Not the anonymous feedback form: everything here shows who wrote it. */
export default function ColleagueFeedbackPage() {
  const received = useQuery({ queryKey: ["feedback-notes", "received"], queryFn: () => api.feedbackReceived() });
  const given = useQuery({ queryKey: ["feedback-notes", "given"], queryFn: api.feedbackGiven });
  const pending = useQuery({ queryKey: ["360", "pending"], queryFn: api.pending360 });
  const [drawer, setDrawer] = useState<"give" | Pending360 | null>(null);
  const [done, setDone] = useState("");
  const tabs: Tab[] = [
    ...(pending.data && pending.data.length > 0 ? [{ id: "asked", label: `360 feedback asked of you (${pending.data.length})` }] : []),
    { id: "received", label: "Received" }, { id: "given", label: "Given" },
  ];
  const [tab, setTab] = useTab(tabs.map((t) => t.id));
  const give = () => { setDone(""); setDrawer("give"); };
  return (
    <div className="page">
      <PageHeader title="Feedback to colleagues" description={<>Feedback here carries your name. The person and their manager can read it. For anonymous feedback about the company, use Anonymous feedback.</>}
        actions={<button className="primary" onClick={give}>Give feedback</button>} />
      {done && <p className="ui-callout info" role="status">{done}</p>}
      <Tabs tabs={tabs} active={tab} onChange={setTab} label="Feedback lists">
        {tab === "asked" && pending.data && (
          <div className="table-wrap"><table className="grid"><thead><tr><th>About</th><th>Cycle</th><th><span className="sr-only">Actions</span></th></tr></thead>
            <tbody>{pending.data.map((r) => (
              <tr key={r.request_id}><td>{r.about} <span className="muted ui-num">{r.about_code}</span></td><td>{r.cycle_name}</td>
                <td className="actions"><button onClick={() => { setDone(""); setDrawer(r); }} aria-label={`Answer about ${r.about}`}>Answer</button></td></tr>
            ))}</tbody></table></div>
        )}
        {tab === "received" && <Notes q={received} empty="No feedback received yet" who={(n) => n.from} />}
        {tab === "given" && <Notes q={given} empty="You have not given feedback yet" who={(n) => n.to && `To ${n.to}`} action={<button onClick={give}>Give feedback</button>} />}
      </Tabs>
      <Drawer open={drawer === "give"} title="Give feedback" onClose={() => setDrawer(null)}>
        <Give onSent={() => { setDrawer(null); setDone("Feedback sent."); setTab("given"); }} />
      </Drawer>
      <Drawer open={!!drawer && drawer !== "give"} title={drawer && drawer !== "give" ? `360 feedback about ${drawer.about}` : ""} onClose={() => setDrawer(null)}>
        {drawer && drawer !== "give" && <Answer360 key={drawer.request_id} r={drawer} onDone={(declined) => { setDrawer(null); setDone(declined ? "Request declined." : "Answer sent."); }} />}
      </Drawer>
    </div>
  );
}

function Give({ onSent }: { onSent: () => void }) {
  const qc = useQueryClient();
  const [f, setF] = useState({ code: "", kind: "recognition", text: "" });
  const go = useMutation({
    mutationFn: () => api.giveFeedback(f.code.trim().toUpperCase(), f.kind, f.text.trim()),
    onSuccess: () => { setF({ ...f, code: "", text: "" }); qc.invalidateQueries({ queryKey: ["feedback-notes"] }); onSent(); },
  });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); go.mutate(); }}>
      <label>Colleague's employee code<input required pattern="EMP-[0-9]{1,6}" placeholder="EMP-021" value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} /></label>
      <label>Kind<select value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}><option value="recognition">Recognition</option><option value="suggestion">Suggestion</option></select></label>
      <label className="wide">Feedback<textarea required minLength={3} maxLength={500} rows={3} value={f.text} onChange={(e) => setF({ ...f, text: e.target.value })} /></label>
      <p className="ui-help wide">Sent with your name. The person and their manager can read it.</p>
      <div className="buttons wide"><button className="primary" disabled={go.isPending}>Send feedback</button></div>
      {go.isError && <p className="error wide" role="alert">{errorText(go.error)}</p>}
    </form>
  );
}

function Notes({ q, empty, who, action }: { q: { data?: FeedbackNote[]; isError: boolean; error: unknown }; empty: string; who: (n: FeedbackNote) => string | null | undefined; action?: ReactNode }) {
  if (q.isError) return <p className="error" role="alert">{errorText(q.error)}</p>;
  if (!q.data) return <Loading />;
  if (q.data.length === 0) return <EmptyState title={empty} action={action} />;
  return (
    <ul className="stack">{q.data.map((n) => (
      <li key={n.at + n.text.slice(0, 20)} className="ui-card">
        <div className="title-row"><StatusBadge tone={n.kind === "recognition" ? "good" : "neutral"}>{humanize(n.kind)}</StatusBadge><span className="muted">{who(n)}</span><span className="muted ui-num">{n.at.slice(0, 10)}</span></div>
        <p>{n.text}</p>
      </li>
    ))}</ul>
  );
}

function Answer360({ r, onDone }: { r: Pending360; onDone: (declined: boolean) => void }) {
  const qc = useQueryClient();
  const [f, setF] = useState({ strengths: "", improve: "", rating: "" });
  const go = useMutation({
    mutationFn: (decline: boolean) => api.answer360(r.request_id, { strengths: f.strengths.trim(), improve: f.improve.trim(), rating: f.rating ? Number(f.rating) : null, decline }),
    onSuccess: (_d, decline) => { qc.invalidateQueries({ queryKey: ["360"] }); onDone(decline); },
  });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); go.mutate(false); }}>
      <p className="ui-help wide"><span className="ui-num">{r.about_code}</span>, {r.cycle_name}. Their manager and HR see your answer with your name. {r.about} sees it without your name, together with the others.</p>
      <label className="wide">What they do well<textarea required minLength={3} maxLength={1000} rows={3} value={f.strengths} onChange={(e) => setF({ ...f, strengths: e.target.value })} /></label>
      <label className="wide">What they could do better<textarea required minLength={3} maxLength={1000} rows={3} value={f.improve} onChange={(e) => setF({ ...f, improve: e.target.value })} /></label>
      <label>Overall (optional)<select value={f.rating} onChange={(e) => setF({ ...f, rating: e.target.value })}>
        <option value="">No rating</option>{[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}</select></label>
      <div className="buttons wide"><button className="primary" disabled={go.isPending}>Send my answer</button>
        <button type="button" disabled={go.isPending} onClick={() => window.confirm("Decline to answer?") && go.mutate(true)}>Decline</button></div>
      {go.isError && <p className="error wide" role="alert">{errorText(go.error)}</p>}
    </form>
  );
}
