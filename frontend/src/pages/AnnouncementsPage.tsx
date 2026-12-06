import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText } from "../format";
import type { Me } from "../types";
import Drawer from "../components/ui/Drawer";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";

/** Published announcements for everyone. An HR executive drafts (the HR manager approves from Approvals); the HR manager publishes directly. */
export default function AnnouncementsPage({ user }: { user: Me }) {
  const can = (p: string) => user.permissions.includes(p);
  const publish = can("announcement.publish");
  const writer = publish || can("announcement.draft");
  const list = useQuery({ queryKey: ["announcements"], queryFn: api.announcements });
  const [writing, setWriting] = useState(false);
  const [done, setDone] = useState("");
  return (
    <div className="page">
      <PageHeader title="Announcements"
        actions={writer && <button className="primary" onClick={() => { setDone(""); setWriting(true); }}>{publish ? "Publish an announcement" : "Draft an announcement"}</button>} />
      {done && <p className="ui-callout info" role="status">{done}</p>}
      {writer && <Drafts />}
      <section aria-labelledby="published-title">
        {writer && <h3 id="published-title">Published</h3>}
        {list.isPending ? <Loading /> : list.isError ? <p className="error" role="alert">{errorText(list.error)}</p> : list.data.length === 0 ? <EmptyState title="No announcements yet" /> : (
          <ul className="stack">{list.data.map((a) => (
            <li key={a.id} className="card">
              <span className="title-row"><strong>{a.title}</strong>{a.audience !== "all" && <StatusBadge>{a.audience}</StatusBadge>}</span>
              {a.published_at && <span className="muted ui-num">{a.published_at.slice(0, 10)}</span>}
              <span className="pre">{a.body}</span>
            </li>
          ))}</ul>
        )}
      </section>
      {writer && (
        <Drawer open={writing} title={publish ? "Publish an announcement" : "Draft an announcement"} onClose={() => setWriting(false)}>
          <Write publish={publish} onSent={() => { setWriting(false); setDone(publish ? "Announcement published." : "Draft sent. Nothing is sent until the HR manager approves it."); }} />
        </Drawer>
      )}
    </div>
  );
}

function Write({ publish, onSent }: { publish: boolean; onSent: () => void }) {
  const qc = useQueryClient();
  const lists = useQuery({ queryKey: ["masterdata"], queryFn: api.masterData });
  const [f, setF] = useState({ title: "", body: "", audience: "all" });
  const send = useMutation({
    mutationFn: async (): Promise<unknown> => (publish ? api.publishAnnouncement(f) : api.draftAnnouncement(f)),
    onSuccess: () => { setF({ title: "", body: "", audience: "all" }); ["announcements", "approvals"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); onSent(); },
  });
  return (
    <form className="form drawer-form" onSubmit={(e) => { e.preventDefault(); send.mutate(); }}>
      <label className="wide">Title<input required minLength={3} maxLength={120} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></label>
      <label>Audience<select value={f.audience} onChange={(e) => setF({ ...f, audience: e.target.value })}>
        <option value="all">Everyone</option>{lists.data?.departments.map((d) => <option key={d.code} value={d.code}>{d.name}</option>)}</select></label>
      <label className="wide">Text<textarea required minLength={3} maxLength={2000} rows={8} value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} /></label>
      <p className="ui-help wide">{publish ? "Sent now to everyone in the audience." : "Goes to the HR manager; nothing is sent until they approve it."} Account, card and ID numbers are refused.</p>
      <div className="buttons wide"><button className="primary" disabled={send.isPending}>{publish ? "Publish now" : "Send for approval"}</button></div>
      {send.isError && <p className="error wide" role="alert">{errorText(send.error)}</p>}
    </form>
  );
}

function Drafts() {
  const q = useQuery({ queryKey: ["announcements", "drafts"], queryFn: api.announcementDrafts });
  if (!q.data?.length) return null;
  return (
    <section aria-labelledby="drafts-title">
      <h3 id="drafts-title">Drafts</h3>
      <div className="table-wrap"><table className="grid"><thead><tr><th>Title</th><th>Audience</th><th>By</th><th>Status</th></tr></thead>
        <tbody>{q.data.map((d) => <tr key={d.id}><td>{d.title}</td><td>{d.audience}</td><td>{d.author}</td>
          <td><Status value={d.status === "pending" ? "waiting_for_approval" : d.status} tone={d.status === "pending" ? "warn" : undefined} /></td></tr>)}</tbody></table></div>
    </section>
  );
}
