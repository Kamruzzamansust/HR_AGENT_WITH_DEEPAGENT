"""Permission matrix as data (plan §6.1). Grows with each phase; tools and services call authorize()."""
from hr_agent.agents.context import HRRequestContext

ROLES = ("employee", "manager", "hr_executive", "hr_manager", "payroll_officer", "sysadmin")
CHAT_ROLES = tuple(r for r in ROLES if r != "sysadmin")  # sysadmin: technical endpoints only

_SELF = {"profile.read_self", "knowledge.search", "ticket.create_self", "letter.verification_self",
         "leave.read_self", "leave.submit_self", "leave.cancel_self", "attendance.read_self",
         # employee relations: anyone may raise a grievance, see their own cases, read announcements and notifications, and look up holidays and own tickets
         "grievance.register_self", "grievance.read_self", "announcement.read", "notification.read_self", "ticket.read_self", "holiday.read",
         "voice.use",  # talk to the assistant (version 1 voice tools only read the caller's own low-sensitivity data)
         "feedback.submit",  # voluntary and anonymous (stored without the person's id), through the feedback form only
         "payroll.read_self", "performance.read_self",  # own salary slips (after hand-off), own appraisals, skill gaps, PIP and training
         "lifecycle.complete_task"}  # completing a lifecycle task is data-scoped to the person's own department (IT, Finance, HR, Admin)
_RECRUIT_READ = {"recruit.read_all"}
_RECRUIT_HR = _RECRUIT_READ | {"recruit.screen", "recruit.shortlist", "recruit.schedule", "recruit.draft_email"}
_ANALYTICS = {"analytics.query", "report.monthly"}  # aggregates only; payroll and demographic views need their own permission
_LIFECYCLE_HR = {"lifecycle.read_all", "lifecycle.start_onboarding", "lifecycle.propose"}
_PERFORMANCE_HR = {"performance.read_all", "training.assign"}  # HR roles read everyone's development data and assign training
_PROACTIVE_HR = {"monitor.read", "compliance.read", "anomaly.read", "forecast.read", "policy.conflicts", "feedback.read"}  # scheduled-check findings, forecasts, policy conflicts, feedback aggregates (HR only)
_APPROVER = {"approval.list", "approval.decide"}  # which requests a caller may decide is data-scoped in services/approvals.py
PERMISSIONS: dict[str, set[str]] = {
    "employee": set(_SELF),
    "manager": set(_SELF) | _APPROVER | {"recruit.read_assigned", "recruit.shortlist", "lifecycle.read_reports", "performance.read_reports", "promotion.propose"},  # decides their reports' requests; recruitment: own vacancies only
    "hr_executive": set(_SELF) | _RECRUIT_HR | _ANALYTICS | _LIFECYCLE_HR | _PERFORMANCE_HR | _PROACTIVE_HR | {"pip.propose", "promotion.propose", "grievance.read_assigned", "grievance.acknowledge", "announcement.draft"} | {"attendance.import", "recruit.propose_decision"},  # proposes; the HR manager approves
    "hr_manager": set(_SELF) | _APPROVER | _RECRUIT_HR | _ANALYTICS | {"lifecycle.read_all", "lifecycle.complete_any", "payroll.summary", "grievance.read_all", "grievance.acknowledge", "announcement.publish"} | {"analytics.payroll", "analytics.demographics"} | _PERFORMANCE_HR | _PROACTIVE_HR | {"monitor.run", "anomaly.payroll", "knowledge.search_superseded", "attendance.import"},
    "payroll_officer": set(_SELF) | _ANALYTICS | {"analytics.payroll", "payroll.preview", "payroll.prepare", "anomaly.payroll"},  # sees only the pay-related anomaly flags  # full prepare; approval and disbursement are other people's
    "sysadmin": {"lifecycle.complete_task", "grievance.register_self", "grievance.read_self", "notification.read_self"},  # own concerns and notices only;  # no automatic HR data access; may only complete IT tasks of their own department
}


class Forbidden(PermissionError):
    pass


def authorize(ctx: HRRequestContext, action: str) -> None:
    if action not in PERMISSIONS.get(ctx.role, set()):
        raise Forbidden(f"role '{ctx.role}' may not perform '{action}'")
