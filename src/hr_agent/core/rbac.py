"""Permission matrix as data (plan §6.1). Grows with each phase; tools and services call authorize()."""
from hr_agent.agents.context import HRRequestContext

ROLES = ("employee", "manager", "hr_executive", "hr_manager", "payroll_officer", "sysadmin")
CHAT_ROLES = tuple(r for r in ROLES if r != "sysadmin")  # sysadmin: technical endpoints only

_SELF = {"profile.read_self", "knowledge.search", "ticket.create_self", "letter.verification_self",
         "leave.read_self", "leave.submit_self", "leave.cancel_self", "attendance.read_self",
         "benefits.self",  # own dependants, claims and loans
         # employee relations: anyone may raise a grievance, see their own cases, read announcements and notifications, and look up holidays and own tickets
         "grievance.register_self", "grievance.read_self", "announcement.read", "notification.read_self", "ticket.read_self", "holiday.read",
         "voice.use",  # talk to the assistant (version 1 voice tools only read the caller's own low-sensitivity data)
         "feedback.submit",  # voluntary and anonymous (stored without the person's id), through the feedback form only
         "payroll.read_self", "performance.read_self",  # own salary slips (after hand-off), own appraisals, skill gaps, PIP and training
         "performance.self_review", "performance.evaluate",  # own goals and self review; rating the people whose review form names you as reviewer (data-scoped)
         "lifecycle.complete_task",  # completing a lifecycle task is data-scoped to the person's own department (IT, Finance, HR, Admin)
         "approval.read_self",  # the status of requests the person submitted
         "feedback.give", "training.enrol",  # attributed feedback to colleagues (continuous, 360 answers); asking for a course, own certificates
         "asset.read_self",  # the assets the person holds
         "directory.read",  # colleagues' work details and the org chart; personal and restricted fields have their own permissions
         "profile.update_self",  # own work phone number; anything else on the record is changed by HR
         "signature.self",  # sign letters and policies sent to the person, see their own issued letters
         "discipline.self", "discipline.report",
         "survey.respond"}  # anonymous engagement surveys (no employee id on the answers)  # own disciplinary charge, reply and outcome; reporting a direct report's conduct (data-scoped)
_RECRUIT_READ = {"recruit.read_all"}
_RECRUIT_HR = _RECRUIT_READ | {"recruit.screen", "recruit.shortlist", "recruit.schedule", "recruit.draft_email", "recruit.manage"}  # manage: vacancies and adding candidates
_ANALYTICS = {"analytics.query", "report.monthly"}  # aggregates only; payroll and demographic views need their own permission
_LIFECYCLE_HR = {"lifecycle.read_all", "lifecycle.start_onboarding", "lifecycle.propose"}
_PERFORMANCE_HR = {"performance.read_all", "training.assign", "performance.cycle_manage"}  # HR roles read everyone's development data, assign training, run review cycles
_PROACTIVE_HR = {"monitor.read", "compliance.read", "anomaly.read", "forecast.read", "policy.conflicts", "feedback.read"}  # scheduled-check findings, forecasts, policy conflicts, feedback aggregates (HR only)
_APPROVER = {"approval.list", "approval.decide"}
_LEAVE_TEAM = {"leave.read_team"}  # who is away, without the leave type; managers see direct reports
_LEAVE_ALL = _LEAVE_TEAM | {"leave.read_all"}  # HR sees the whole company
_PEOPLE_HR = {"employee.read_all", "employee.create", "employee.update", "asset.manage"}  # full records (former staff too), new hires, plain corrections
_RESTRICTED = {"employee.read_restricted"}  # national ID, tax ID, bank account, masked to the last four  # which requests a caller may decide is data-scoped in services/approvals.py
PERMISSIONS: dict[str, set[str]] = {
    "employee": set(_SELF),
    "manager": set(_SELF) | _APPROVER | _LEAVE_TEAM | {"recruit.read_assigned", "recruit.shortlist", "lifecycle.read_reports", "lifecycle.request_termination", "performance.read_reports", "promotion.propose", "roster.manage_team"},  # decides their reports' requests; recruitment: own vacancies only
    "hr_executive": set(_SELF) | {"payment.details", "roster.manage", "leave.adjust", "benefits.manage"} | _LEAVE_ALL | _PEOPLE_HR | _RECRUIT_HR | _ANALYTICS | _LIFECYCLE_HR | _PERFORMANCE_HR | _PROACTIVE_HR | {"pip.propose", "promotion.propose", "letter.generate", "signature.verify", "discipline.enquire", "survey.read", "ticket.manage", "grievance.read_assigned", "grievance.acknowledge", "announcement.draft"} | {"attendance.import", "recruit.propose_decision"},  # proposes; the HR manager approves
    "hr_manager": set(_SELF) | _APPROVER | _LEAVE_ALL | _PEOPLE_HR | _RESTRICTED | {"leave.adjust", "leave.policy", "benefits.manage", "training.budget", "payroll.policy", "payroll.tax", "payroll.fund", "payment.details", "roster.manage", "masterdata.manage", "compensation.read", "performance.calibrate", "knowledge.manage", "letter.generate", "letter.template", "signature.verify", "discipline.manage", "discipline.enquire", "survey.manage", "survey.read", "ticket.manage", "audit.read"} | _RECRUIT_HR | _ANALYTICS | {"lifecycle.read_all", "lifecycle.complete_any", "payroll.summary", "grievance.read_all", "grievance.acknowledge", "announcement.publish"} | {"analytics.payroll", "analytics.demographics"} | _PERFORMANCE_HR | _PROACTIVE_HR | {"monitor.run", "anomaly.payroll", "knowledge.search_superseded", "attendance.import"},
    "payroll_officer": set(_SELF) | _RESTRICTED | _ANALYTICS | {"compensation.read", "compensation.propose", "analytics.payroll", "payroll.preview", "payroll.prepare", "payroll.tax", "payroll.fund", "payment.details", "anomaly.payroll"},  # sees only the pay-related anomaly flags  # full prepare; approval and disbursement are other people's
    "sysadmin": {"lifecycle.complete_task", "approval.read_self", "grievance.register_self", "grievance.read_self", "notification.read_self", "user.manage", "audit.read"},  # own concerns, own requests and notices only; no automatic HR data access; may only complete IT tasks of their own department
}


class Forbidden(PermissionError):
    pass


def permissions_for(role: str) -> list[str]:
    return sorted(PERMISSIONS.get(role, set()))


def can(ctx: HRRequestContext, action: str) -> bool:
    return action in PERMISSIONS.get(ctx.role, set())


def authorize(ctx: HRRequestContext, action: str) -> None:
    if action not in PERMISSIONS.get(ctx.role, set()):
        raise Forbidden(f"role '{ctx.role}' may not perform '{action}'")
