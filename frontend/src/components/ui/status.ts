import type { Tone } from "./StatusBadge";

// The tone of a workflow status. Unknown values stay neutral; the text always says what the status is.
const GOOD = ["approved", "active", "completed", "complete", "done", "paid", "released", "signed", "accepted", "hired", "resolved", "verified",
  "present", "credited", "settled", "filled", "acknowledged", "ok", "enrolled", "confirmed", "published", "succeeded"];
const WARN = ["pending", "requested", "submitted", "in_progress", "forwarded", "queued", "running", "waiting", "prepared", "invited", "late",
  "onboarding", "on_hold", "handed_to_finance", "under_review", "self_review", "manager_review", "due", "investigating", "awaiting"];
const BAD = ["rejected", "declined", "cancelled", "canceled", "failed", "withdrawn", "overdue", "expired", "absent", "terminated", "error", "denied", "breached"];

export function statusTone(status: string | null | undefined): Tone {
  const s = (status ?? "").toLowerCase();
  return GOOD.includes(s) ? "good" : WARN.includes(s) ? "warn" : BAD.includes(s) ? "bad" : "neutral";
}
