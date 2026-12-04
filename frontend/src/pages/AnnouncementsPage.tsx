import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize } from "../format";
import type { Me } from "../types";

/** Published announcements for everyone. An HR executive drafts (the HR manager approves from Approvals); the HR manager publishes directly. */
export default function AnnouncementsPage({ user }: { user: Me }) {
  const can = (p: string) => user.permissions.includes(p);
  const list = useQuery({ queryKey: ["announcements"], queryFn: api.announcements });
  return (
    <div className="page">
      <h2>Announcements</h2>
      {(can("announcement.publish") || can("announcement.draft")) && <Write publish={can("announcement.publish")} />}
      {(can("announcement.publish") || can("announcement.draft")) && <Drafts />}
      <section>
        {list.isPending ? <p className="muted">Loading…</p> : list.isError ? <p className="error">{errorText(list.error)}</p> : list.data.length === 0 ? <p className="muted">Nothing yet.</p> : (
          <ul className="stack">{list.data.map((a) => (
            <li key={a.id} className="card"><strong>{a.title} <span className="muted">{a.published_at?.slice(0, 10)}{a.audience !== "all" ? ` · ${a.audience}` : ""}</span></strong>
              <span className="pre">{a.body}</span></li>
          ))}</ul>
        )}
      </section>
    </div>
  );
}

function Write({ publish }: { publish: boolean }) {
  const qc = useQueryClient();
  const lists = useQuery({ queryKey: ["masterdata"], queryFn: api.masterData });
  const [f, setF] = useState({ title: "", body: "", audience: "all" });
  const send = useMutation({
    mutationFn: async (): Promise<unknown> => (publish ? api.publishAnnouncement(f) : api.draftAnnouncement(f)),
    onSuccess: () => { setF({ title: "", body: "", audience: "all" }); ["announcements", "approvals"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })); },
  });
  return (
    <details className="card">
      <summary>{publish ? "Publish an announcement" : "Draft an announcement"}</summary>
      <form className="form" onSubmit={(e) => { e.preventDefault(); send.mutate(); }}>
        <label className="wide">Title<input required minLength={3} maxLength={120} value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></label>
        <label>Audience<select value={f.audience} onChange={(e) => setF({ ...f, audience: e.target.value })}>
          <option value="all">Everyone</option>{lists.data?.departments.map((d) => <option key={d.code} value={d.code}>{d.name}</option>)}</select></label>
        <label className="wide">Text<textarea required minLength={3} maxLength={2000} rows={5} value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} /></label>
        <p className="muted wide">{publish ? "Sent now to everyone in the audience." : "Goes to the HR manager; nothing is sent until they approve it."} Account, card and ID numbers are refused.</p>
        <div className="buttons"><button className="primary" disabled={send.isPending}>{publish ? "Publish" : "Send for approval"}</button></div>
        {send.isError && <p className="error wide">{errorText(send.error)}</p>}
        {send.isSuccess && <p className="wide" role="status">{publish ? "Published." : "Waiting for the HR manager."}</p>}
      </form>
    </details>
  );
}

function Drafts() {
  const q = useQuery({ queryKey: ["announcements", "drafts"], queryFn: api.announcementDrafts });
  if (!q.data?.length) return null;
  return (
    <section>
      <h3>Drafts</h3>
      <table className="grid"><thead><tr><th>Title</th><th>Audience</th><th>By</th><th>Status</th></tr></thead>
        <tbody>{q.data.map((d) => <tr key={d.id}><td>{d.title}</td><td>{d.audience}</td><td>{d.author}</td><td>{humanize(d.status === "pending" ? "waiting_for_approval" : d.status)}</td></tr>)}</tbody></table>
    </section>
  );
}
