import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize, isReceipt } from "../format";
import type { Me, PendingApproval } from "../types";

const COMMON = new Set(["id", "type", "status", "required_role", "created_at", "expires_at"]);

export default function ApprovalsPage({ user }: { user: Me }) {
  const mine = useQuery({ queryKey: ["approvals", "mine"], queryFn: api.myRequests });
  return (
    <div className="page">
      <h2>Approvals</h2>
      {user.permissions.includes("approval.list") && <Inbox />}
      <section>
        <h3>My requests</h3>
        {mine.isPending ? <p className="muted">Loading…</p> : mine.isError ? <p className="error">{errorText(mine.error)}</p> : mine.data.length === 0 ? <p className="muted">You have not sent any requests.</p> : (
          <table className="grid">
            <thead><tr><th>Request</th><th>Sent</th><th>Status</th><th>Decided</th></tr></thead>
            <tbody>{mine.data.map((r) => (
              <tr key={r.id}><td>{humanize(r.type)} <span className="muted">#{r.id}</span></td><td>{r.created_at.slice(0, 10)}</td><td>{humanize(r.status)}</td><td>{r.decided_at?.slice(0, 10) ?? ""}</td></tr>
            ))}</tbody>
          </table>
        )}
      </section>
    </div>
  );
}

function Inbox() {
  const pending = useQuery({ queryKey: ["approvals", "pending"], queryFn: api.pendingApprovals });
  return (
    <section>
      <h3>Waiting for my decision</h3>
      {pending.isPending ? <p className="muted">Loading…</p> : pending.isError ? <p className="error">{errorText(pending.error)}</p> : pending.data.length === 0 ? <p className="muted">Nothing waits for you.</p> : (
        <ul className="stack">{pending.data.map((a) => <Decision key={a.id} item={a} />)}</ul>
      )}
    </section>
  );
}

/** One request: what the handler shows the approver, then approve or reject. The server re-checks eligibility and the request's data. */
function Decision({ item }: { item: PendingApproval }) {
  const qc = useQueryClient();
  const [reason, setReason] = useState("");
  const [fileError, setFileError] = useState("");
  const decide = useMutation({
    mutationFn: (d: "approve" | "reject") => api.decide(item.id, d, reason.trim() || undefined),
    // a leave decision changes the team calendar; a hiring decision moves the application on its board
    onSuccess: () => ["approvals", "dashboard", "leave", "vacancies", "vacancy", "application", "candidate", "payroll", "salary", "announcements", "benefits", "loans", "home-office", "letters", "signatures"].forEach((k) => qc.invalidateQueries({ queryKey: [k] })),
  });
  // plain values, plus one level of grouped values (e.g. a payroll run compared with the previous month); lists are shown below
  const facts = Object.entries(item).flatMap(([k, v]): [string, unknown][] =>
    COMMON.has(k) || k === "letter_details" || v === null || v === "" || Array.isArray(v) ? [] : typeof v === "object"
      ? Object.entries(v as object).filter(([, v2]) => v2 !== null && v2 !== "").map(([k2, v2]): [string, unknown] => [`${k}: ${humanize(k2)}`, v2]) : [[k, v]]);
  const letterText = (item.letter_details as { text?: unknown } | undefined)?.text; // the full letter, shown as plain text below
  const warnings = Array.isArray(item.team_warnings) ? (item.team_warnings as string[]) : [];
  const flags = Array.isArray(item.flags) ? (item.flags as string[]) : []; // screening found something a person must check before deciding

  return (
    <li className="card">
      <strong>{humanize(item.type)} <span className="muted">#{item.id}</span></strong>
      <dl className="facts">{facts.map(([k, v]) => <div key={k}><dt>{humanize(k)}</dt><dd>{isReceipt(v)
        ? <button type="button" onClick={() => { setFileError(""); api.downloadProtected(v, "receipt").catch((e) => setFileError(errorText(e))); }}>Open receipt</button> : String(v)}</dd></div>)}</dl>
      {typeof letterText === "string" && <pre className="letter">{letterText}</pre>}
      {fileError && <p className="error">{fileError}</p>}
      {warnings.length > 0 && <ul className="muted">{warnings.map((w) => <li key={w}>{w}</li>)}</ul>}
      {flags.length > 0 && <p className="error" role="alert">Needs a person to read the CV before deciding: {flags.map(humanize).join(", ")}. The screening score may be unreliable.</p>}
      <label>Note to the requester (optional)<input maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} /></label>
      <div className="buttons">
        <button className="primary" disabled={decide.isPending} onClick={() => decide.mutate("approve")}>Approve</button>
        <button disabled={decide.isPending} onClick={() => decide.mutate("reject")}>Reject</button>
      </div>
      {decide.isError && <p className="error">{errorText(decide.error)}</p>}
    </li>
  );
}
