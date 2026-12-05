import type { Me } from "../types";

export interface NavItem { to: string; label: string; section: string }

/** [path, menu label (null: reachable but not in the menu), permission(s) that unlock it (any one)]. One list for the menu and the routes. */
const ROUTES: [string, string | null, string | string[] | null][] = [
  ["/", "Home", null],
  ["/profile", "My profile", "profile.read_self"],
  ["/leave", "Leave", "leave.read_self"],
  ["/attendance", "Attendance", "attendance.read_self"],
  ["/approvals", "Approvals", "approval.read_self"],
  ["/people", "People", "directory.read"],
  ["/people/new", null, "employee.create"],
  ["/people/:code", null, "directory.read"],
  ["/org", "Org chart", "directory.read"],
  ["/masterdata", "Master data", "directory.read"],
  ["/workflows", "Onboarding and exits", "lifecycle.read_all"],
  ["/terminations", "Terminations", ["lifecycle.read_all", "lifecycle.request_termination"]],
  ["/tasks", "My tasks", "lifecycle.complete_task"],
  ["/assets", "Assets", "asset.manage"],
  ["/rosters", "Rosters and overtime", ["roster.manage", "roster.manage_team"]],
  ["/leave-adjustments", "Leave adjustments", "leave.adjust"],
  ["/payslips", "My payslips", "payroll.read_self"],
  ["/benefits", "Benefits", "benefits.self"],
  ["/sign", "Sign", "signature.self"],
  ["/my-cases", "My cases", ["discipline.self", "discipline.report"]],
  ["/benefits-admin", "Claims, loans and plans", "benefits.manage"],
  ["/payroll", "Payroll", ["payroll.preview", "payroll.summary"]],
  ["/recruitment", "Recruitment", ["recruit.read_all", "recruit.read_assigned"]],
  ["/recruitment/:code", null, ["recruit.read_all", "recruit.read_assigned"]],
  ["/recruitment/applications/:ref", null, ["recruit.read_all", "recruit.read_assigned"]],
  ["/interviews", "My interviews", ["recruit.schedule", "recruit.read_assigned"]],
  ["/reviews", "My review", "performance.self_review"],
  ["/development", "My development", "performance.read_self"],
  ["/colleague-feedback", "Feedback to colleagues", "feedback.give"],
  ["/training", "Training", "performance.read_all"],
  ["/reviews/forms/:id", null, ["performance.evaluate", "performance.cycle_manage"]],
  ["/reviews/cycles", "Review cycles", "performance.cycle_manage"],
  ["/helpdesk", "Help desk", "ticket.read_self"],
  ["/admin/audit", "Audit log", "audit.read"],
  ["/admin/users", "Logins and roles", "user.manage"],
  ["/helpdesk/:id", null, "ticket.read_self"],
  ["/helpdesk/queue", "Help desk queue", "ticket.manage"],
  ["/library", "Policy library", "knowledge.search"],
  ["/letters", "Letters", ["letter.verification_self", "letter.generate"]],
  ["/announcements", "Announcements", "announcement.read"],
  ["/grievances", "Grievances", "grievance.register_self"],
  ["/grievances/:code", null, "grievance.acknowledge"],
  ["/feedback", "Anonymous feedback", "feedback.submit"],
  ["/surveys", "Surveys", ["survey.respond", "survey.read"]],
  ["/discipline", "Disciplinary cases", "discipline.enquire"],
  ["/signature-records", "Signature records", "signature.verify"],
  ["/analytics", "Analytics", ["analytics.query", "report.monthly"]],
  ["/reports", "Reports", "analytics.query"],
  ["/monitoring", "Monitoring", ["monitor.read", "compliance.read", "anomaly.read", "anomaly.payroll", "forecast.read", "policy.conflicts", "feedback.read"]],
];

/** Menu sections, in display order; a page's section is looked up by its path. */
const ORDER = ["", "Me", "Help and policies", "People", "Hiring", "Pay", "HR desk", "Insight", "Administration", "Assistant"];
const SECTION: Record<string, string> = {
  "/": "",
  "/profile": "Me",
  "/leave": "Me",
  "/attendance": "Me",
  "/approvals": "Me",
  "/payslips": "Me",
  "/benefits": "Me",
  "/sign": "Me",
  "/my-cases": "Me",
  "/reviews": "Me",
  "/development": "Me",
  "/colleague-feedback": "Me",
  "/tasks": "Me",
  "/interviews": "Me",
  "/helpdesk": "Help and policies",
  "/library": "Help and policies",
  "/letters": "Help and policies",
  "/announcements": "Help and policies",
  "/grievances": "Help and policies",
  "/feedback": "Help and policies",
  "/surveys": "Help and policies",
  "/people": "People",
  "/org": "People",
  "/masterdata": "People",
  "/workflows": "People",
  "/terminations": "People",
  "/assets": "People",
  "/rosters": "People",
  "/leave-adjustments": "People",
  "/training": "People",
  "/reviews/cycles": "People",
  "/recruitment": "Hiring",
  "/payroll": "Pay",
  "/benefits-admin": "Pay",
  "/helpdesk/queue": "HR desk",
  "/discipline": "HR desk",
  "/signature-records": "HR desk",
  "/analytics": "Insight",
  "/reports": "Insight",
  "/monitoring": "Insight",
  "/admin/audit": "Administration",
  "/admin/users": "Administration",
};

const allowed = (me: Me) => ROUTES.filter(([, , perm]) => !perm || [perm].flat().some((p) => me.permissions.includes(p)));

/** Paths this person may open (the router uses this, so a hidden page cannot be opened by typing its address). */
export function routesFor(me: Me): string[] {
  return [...allowed(me).map(([to]) => to), ...(me.can_use_assistant ? ["/assistant"] : [])];
}

/** The menu. The server checks every call again; this only hides what would be refused. */
export function navFor(me: Me): NavItem[] {
  const items = allowed(me).filter(([, label]) => label).map(([to, label]) => ({ to, label: label as string, section: SECTION[to] ?? "Me" }));
  const all = me.can_use_assistant ? [...items, { to: "/assistant", label: "Assistant", section: "Assistant" }] : items;
  return all.sort((a, b) => ORDER.indexOf(a.section) - ORDER.indexOf(b.section)); // stable: keeps the list order within a section
}
