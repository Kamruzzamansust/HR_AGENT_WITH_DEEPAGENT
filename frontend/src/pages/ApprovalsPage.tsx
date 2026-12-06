import { useMutation, useQuery, useQueryClient, type UseQueryResult } from "@tanstack/react-query";
import { useState } from "react";
import * as api from "../api";
import { errorText, humanize, isReceipt } from "../format";
import type { Me, PendingApproval } from "../types";
import EmptyState from "../components/ui/EmptyState";
import Loading from "../components/ui/Loading";
import PageHeader from "../components/ui/PageHeader";
import StatusBadge, { Status } from "../components/ui/StatusBadge";
import Drawer from "../components/ui/Drawer";
import Tabs, { type Tab } from "../components/ui/Tabs";
import useTab from "../components/ui/useTab";

const COMMON = new Set(["id", "type", "status", "required_role", "created_at", "expires_at"]);

const WHO = ["employee_name", "employee", "requested_by", "requester", "full_name", "candidate"];
const who = (a: PendingApproval) => WHO.map((k) => a[k]).find((v) => typeof v === "string" && v) as string | undefined;

export default function ApprovalsPage({ user }: { user: Me }) {
  const approver = user.permissions.includes("approval.list");
  const mine = useQuery({ queryKey: ["approvals", "mine"], queryFn: api.myRequests });
  const pending = useQuery({ queryKey: ["approvals", "pending"], queryFn: api.pendingApprovals, enabled: approver });
  const tabs: Tab[] = [
    ...(approver ? [{ id: "inbox", label: pending.data ? `Waiting for my decision (${pending.data.length})` : "Waiting for my decision" }] : []),
    { id: "mine", label: "My requests" },
  ];
  const [tab, setTab] = useTab(tabs.map((t) => t.id));
  return (
    <div className="page">
      <PageHeader title="Approvals" description={approver ? "Decide requests that wait for you, and follow the ones you sent." : "Follow the requests you sent."} />
      <Tabs tabs={tabs} active={tab} onChange={setTab} label="Approval lists">
        {tab === "inbox" && <Inbox q={pending} />}
        {tab === "mine" && (
          mine.isPending ? <Loading /> : mine.isError ? <p className="error" role="alert">{errorText(mine.error)}</p> : mine.data.length === 0 ? <EmptyState title="You have not sent any requests" /> : (
            <div className="table-wrap"><table className="grid">
              <thead><tr><th>Request</th><th>Sent</th><th>Status</th><th>Decided</th></tr></thead>
              <tbody>{mine.data.map((r) => (
                <tr key={r.id}><td>{humanize(r.type)} <span className="muted ui-num">#{r.id}</span></td><td>{r.created_at.slice(0, 10)}</td><td><Status value={r.status} /></td><td>{r.decided_at?.slice(0, 10) ?? ""}</td></tr>
              ))}</tbody>
            </table></div>
          )
        )}
      </Tabs>
    </div>
  );
}

function Inbox({ q }: { q: UseQueryResult<PendingApproval[]> }) {
  const [type, setType] = useState("");
  const [open, setOpen] = useState<PendingApproval | null>(null);
  const [done, setDone] = useState("");
  if (q.isPending) return <Loading />;
  if (q.isError) return <p className="error" role="alert">{errorText(q.error)}</p>;
  if (q.data.length === 0) return <>{done && <p className="ui-callout info" role="status">{done}</p>}<EmptyState title="Nothing waits for you">New requests appear here and on your home page.</EmptyState></>;
  const types = [...new Set(q.data.map((a) => a.type))].sort();
  const rows = q.data.filter((a) => !type || a.type === type);
  return (
    <>
      {done && <p className="ui-callout info" role="status">{done}</p>}
      {types.length > 1 && (
        <div className="ui-toolbar">
          <label>Type<select value={type} onChange={(e) => setType(e.target.value)}>
            <option value="">All ({q.data.length})</option>
            {types.map((t) => <option key={t} value={t}>{humanize(t)} ({q.data.filter((a) => a.type === t).length})</option>)}
          </select></label>
        </div>
      )}
      <div className="table-wrap"><table className="grid">
        <thead><tr><th>Request</th><th>From</th><th>Sent</th><th>Decide by</th><th>Check</th><th><span className="sr-only">Actions</span></th></tr></thead>
        <tbody>{rows.map((a) => {
          const flagged = (Array.isArray(a.flags) && a.flags.length > 0) || (Array.isArray(a.team_warnings) && a.team_warnings.length > 0);
          return (
            <tr key={a.id}>
              <td>{humanize(a.type)} <span className="muted ui-num">#{a.id}</span></td><td>{who(a) ?? <span className="muted">Not shown</span>}</td>
              <td>{a.created_at.slice(0, 10)}</td><td>{a.expires_at?.slice(0, 10) ?? ""}</td>
              <td>{flagged ? <StatusBadge tone="warn">Read the notes</StatusBadge> : ""}</td>
              <td className="actions"><button onClick={() => { setDone(""); setOpen(a); }} aria-label={`Review ${humanize(a.type)} #${a.id}`}>Review</button></td>
            </tr>
          );
        })}</tbody>
      </table></div>
      <Drawer open={!!open} title={open ? `${humanize(open.type)} #${open.id}` : ""} onClose={() => setOpen(null)}>
        {open && <Decision item={open} onDecided={(d) => { setOpen(null); setDone(`${humanize(open.type)} #${open.id} ${d === "approve" ? "approved" : "rejected"}.`); }} />}
      </Drawer>
    </>
  );
}

/** One request: what the handler shows the approver, then approve or reject. The server re-checks eligibility and the request's data. */
function Decision({ item, onDecided }: { item: PendingApproval; onDecided: (d: "approve" | "reject") => void }) {
  const qc = useQueryClient();
  const [reason, setReason] = useState("");
  const [fileError, setFileError] = useState("");
  const decide = useMutation({
    mutationFn: (d: "approve" | "reject") => api.decide(item.id, d, reason.trim() || undefined),
    // a leave decision changes the team calendar; a hiring decision moves the application on its board
    onSuccess: (_r, d) => { onDecided(d); invalidate(); },
  });
  const invalidate = () => ["approvals", "dashboard", "leave", "vacancies", "vacancy", "application", "candidate", "payroll", "salary", "announcements", "benefits", "loans", "home-office", "letters", "signatures"].forEach((k) => qc.invalidateQueries({ queryKey: [k] }));
  // plain values, plus one level of grouped values (e.g. a payroll run compared with the previous month); lists are shown below
  const facts = Object.entries(item).flatMap(([k, v]): [string, unknown][] =>
    COMMON.has(k) || k === "letter_details" || v === null || v === "" || Array.isArray(v) ? [] : typeof v === "object"
      ? Object.entries(v as object).filter(([, v2]) => v2 !== null && v2 !== "").map(([k2, v2]): [string, unknown] => [`${k}: ${humanize(k2)}`, v2]) : [[k, v]]);
  const letterText = (item.letter_details as { text?: unknown } | undefined)?.text; // the full letter, shown as plain text below
  const warnings = Array.isArray(item.team_warnings) ? (item.team_warnings as string[]) : [];
  const flags = Array.isArray(item.flags) ? (item.flags as string[]) : []; // screening found something a person must check before deciding

  return (
    <div className="decision">
      <p className="ui-help ui-num">Sent {item.created_at.slice(0, 10)}{item.expires_at ? `, decide by ${item.expires_at.slice(0, 10)}` : ""}.</p>
      <dl className="facts">{facts.map(([k, v]) => <div key={k}><dt>{humanize(k)}</dt><dd>{isReceipt(v)
        ? <button type="button" onClick={() => { setFileError(""); api.downloadProtected(v, "receipt").catch((e) => setFileError(errorText(e))); }}>Open receipt</button> : String(v)}</dd></div>)}</dl>
      {typeof letterText === "string" && <pre className="letter">{letterText}</pre>}
      {fileError && <p className="error">{fileError}</p>}
      {warnings.length > 0 && <ul className="ui-callout">{warnings.map((w) => <li key={w}>{w}</li>)}</ul>}
      {flags.length > 0 && <p className="error" role="alert">Needs a person to read the CV before deciding: {flags.map(humanize).join(", ")}. The screening score may be unreliable.</p>}
      <label>Note to the requester (optional)<input maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} /></label>
      <div className="buttons">
        <button className="primary" disabled={decide.isPending} onClick={() => decide.mutate("approve")}>Approve</button>
        <button disabled={decide.isPending} onClick={() => decide.mutate("reject")}>Reject</button>
      </div>
      {decide.isError && <p className="error" role="alert">{errorText(decide.error)}</p>}
    </div>
  );
}
