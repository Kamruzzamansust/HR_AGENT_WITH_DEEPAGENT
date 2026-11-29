"""The scheduled monitors: plain SQL over the HR tables, no model involved. Each detector returns the conditions that exist right now as `Finding`s.

A detector never writes. `service.run_monitor` records the findings, sends the notices once, creates the tasks and resolves what has cleared.
Notices carry employee codes and dates only; grievance notices carry the case code and nothing else.
"""
from datetime import date, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.core import clock
from hr_agent.modules.lifecycle.templates import OWNER_DEPARTMENTS
from hr_agent.modules.monitoring import rules
from hr_agent.modules.monitoring.findings import Finding


async def hr_ids(s: AsyncSession, roles: tuple[str, ...] = ("hr_manager", "hr_executive")) -> list[int]:
    return [r[0] for r in await s.execute(text("select employee_id from hr.users where role = any(:r) order by employee_id"), {"r": list(roles)})]


async def _holidays(s: AsyncSession, a: date, b: date) -> set[date]:
    return {r[0] for r in await s.execute(text("select holiday_date from hr.holidays where holiday_date between :a and :b"), {"a": a, "b": b})}


def _working_days_between(a: date, b: date, hol: set[date]) -> int:
    """Working days after `a` up to and including `b`."""
    n, d = 0, a
    while d < b:
        d += timedelta(days=1)
        n += clock.is_work_day(d, hol)
    return n


async def probation_ending(s: AsyncSession, today: date) -> list[Finding]:
    """Probation ends within 7 days and no probation evaluation is recorded (probation policy 2.2)."""
    rows = (await s.execute(text(
        "select e.id, e.code, e.probation_end, e.manager_id from hr.employees e where e.status='probation' and e.probation_end between :a and :b "
        "and not exists (select 1 from hr.performance_reviews r where r.employee_id=e.id and r.cycle='PROBATION') order by e.probation_end, e.code"),
        {"a": today, "b": today + timedelta(days=rules.PROBATION_WARN_DAYS)})).all()
    hr = await hr_ids(s)
    return [Finding(key=f"{code}:{end.isoformat()}", employee_id=eid, severity="warning", detail=f"Probation ends {end.isoformat()} and no evaluation is recorded",
                    data={"probation_end": end.isoformat(), "days_left": (end - today).days}, notify=[m for m in [mgr] if m] + hr,
                    notice_title="Probation evaluation due", notice_body=f"{code}: probation ends {end.isoformat()} and no evaluation is recorded. The manager submits it; the HR Manager decides.",
                    ref=code, task={"title": f"Probation decision for {code}", "owner": "HR", "due": end})
            for eid, code, end, mgr in rows]


async def contracts_and_documents(s: AsyncSession, today: date) -> list[Finding]:
    """Contracts and employee documents (certifications, signed contracts) that expire within 30 days or have already expired."""
    hr = await hr_ids(s)
    horizon = today + timedelta(days=rules.EXPIRY_WARN_DAYS)
    out: list[Finding] = []
    for eid, code, end, status in (await s.execute(text(
            "select id, code, contract_end, status from hr.employees where contract_end is not null and contract_end <= :h and status in ('active','probation') order by contract_end, code"), {"h": horizon})).all():
        expired = end < today
        out.append(Finding(key=f"contract:{code}:{end.isoformat()}", employee_id=eid, severity="critical" if expired else "warning",
                           detail=f"Contract {'expired' if expired else 'ends'} {end.isoformat()}" + (" and the employee is still active" if expired else ""),
                           data={"contract_end": end.isoformat(), "days_left": (end - today).days}, notify=hr, ref=code,
                           notice_title="Contract expired" if expired else "Contract ending soon", notice_body=f"{code}: contract {'expired on' if expired else 'ends on'} {end.isoformat()}. Renew or start offboarding.",
                           task={"title": f"{'Resolve expired' if expired else 'Renew or end'} contract for {code}", "owner": "HR", "due": min(end, today) if expired else end}))
    for eid, code, doc, exp in (await s.execute(text(
            "select e.id, e.code, d.doc_type, d.expires_on from hr.employee_documents d join hr.employees e on e.id=d.employee_id "
            "where d.expires_on is not null and d.expires_on <= :h and e.status in ('active','probation') and d.status='received' order by d.expires_on, e.code"), {"h": horizon})).all():
        expired = exp < today
        out.append(Finding(key=f"document:{code}:{doc}:{exp.isoformat()}", employee_id=eid, severity="warning" if not expired else "critical",
                           detail=f"{doc} {'expired' if expired else 'expires'} {exp.isoformat()}", data={"expires_on": exp.isoformat(), "days_left": (exp - today).days}, notify=hr, ref=code,
                           notice_title="Document expired" if expired else "Document expiring soon", notice_body=f"{code}: {doc} {'expired on' if expired else 'expires on'} {exp.isoformat()}.",
                           task={"title": f"Renew {doc} for {code}", "owner": "HR", "due": min(exp, today) if expired else exp}))
    return out


async def attendance(s: AsyncSession, today: date) -> list[Finding]:
    """This month's missing check-outs and repeated late arrivals (attendance policy 2.2 and 3.1)."""
    month_start = today.replace(day=1)
    hol = await _holidays(s, month_start - timedelta(days=7), today)
    out: list[Finding] = []
    for eid, code, mgr, day in (await s.execute(text(
            "select e.id, e.code, e.manager_id, a.work_date from hr.attendance_records a join hr.employees e on e.id=a.employee_id "
            "where a.status='missing_checkout' and a.work_date between :a and :b and e.status in ('active','probation') order by a.work_date, e.code"), {"a": month_start, "b": today})).all():
        overdue = _working_days_between(day, today, hol) > rules.MISSING_CHECKOUT_FIX_WORKING_DAYS
        out.append(Finding(key=f"missing_checkout:{code}:{day.isoformat()}", employee_id=eid, severity="warning" if overdue else "info",
                           detail=f"No check-out recorded on {day.isoformat()}" + (", not corrected within 3 working days" if overdue else ""), data={"work_date": day.isoformat(), "overdue": overdue},
                           notify=[eid] + ([mgr] if overdue and mgr else []), ref=code, notice_title="Missing check-out",
                           notice_body=f"No check-out recorded on {day.isoformat()}. Send an attendance correction request within 3 working days."))
    for eid, code, mgr, n in (await s.execute(text(
            "select e.id, e.code, e.manager_id, count(*) from hr.attendance_records a join hr.employees e on e.id=a.employee_id "
            "where a.status='late' and a.work_date between :a and :b and e.status in ('active','probation') group by e.id, e.code, e.manager_id having count(*) > :lim order by e.code"),
            {"a": month_start, "b": today, "lim": rules.LATE_MONTHLY_LIMIT})).all():
        out.append(Finding(key=f"late:{code}:{month_start.strftime('%Y-%m')}", employee_id=eid, severity="warning", detail=f"{n} late arrivals in {month_start.strftime('%Y-%m')}",
                           data={"late_days": n, "month": month_start.strftime("%Y-%m")}, notify=[eid] + ([mgr] if mgr else []), ref=code, notice_title="Repeated late arrivals",
                           notice_body=f"{n} late arrivals so far in {month_start.strftime('%B %Y')}. Attendance policy: the manager and the employee are notified after 3. HR may review repeated lateness."))
    return out


async def approvals_pending(s: AsyncSession, today: date) -> list[Finding]:
    """Pending approvals older than 48 hours remind the approver; older than 96 hours also tell the HR manager."""
    now = datetime.now()
    rows = (await s.execute(text(
        "select id, type, required_role, approver_id, created_at from approval.requests where status='pending' and created_at <= :t order by created_at, id"),
        {"t": now - timedelta(hours=rules.APPROVAL_REMIND_HOURS)})).all()
    hr_mgr = await hr_ids(s, ("hr_manager",))
    out: list[Finding] = []
    for rid, typ, role, approver, created in rows:
        hours = int((now - created).total_seconds() // 3600)
        approvers = [approver] if approver else await hr_ids(s, (role,))
        escalate = hours >= rules.APPROVAL_ESCALATE_HOURS
        out.append(Finding(key=f"approval:{rid}:{'escalated' if escalate else 'reminder'}", severity="warning" if escalate else "info", ref=f"approval:{rid}",
                           detail=f"Approval {rid} ({typ}) has waited {hours} hours", data={"approval_id": rid, "hours": hours, "type": typ},
                           notify=approvers + (hr_mgr if escalate else []), notice_title="Approval waiting for your decision" if not escalate else "Approval overdue",
                           notice_body=f"Request {rid} ({typ.replace('_', ' ')}) has been waiting {hours} hours. Please decide or reject it."))
    return out


async def training_overdue(s: AsyncSession, today: date) -> list[Finding]:
    """Mandatory training past its due date: one notice per person per week to the employee and the manager."""
    week = today.isocalendar()
    rows = (await s.execute(text(
        "select e.id, e.code, e.manager_id, count(*), min(t.due_date) from hr.training_records t join hr.training_programs p on p.id=t.program_id join hr.employees e on e.id=t.employee_id "
        "where p.mandatory and t.status <> 'completed' and t.due_date < :d and e.status in ('active','probation') group by e.id, e.code, e.manager_id order by e.code"), {"d": today})).all()
    return [Finding(key=f"{code}:{week.year}-W{week.week:02d}", employee_id=eid, severity="info", detail=f"{n} mandatory training course(s) overdue", data={"overdue": n, "oldest_due": due.isoformat()},
                    notify=[eid] + ([mgr] if mgr else []), ref=code, notice_title="Mandatory training overdue", notice_body=f"{code}: {n} mandatory training course(s) are past their due date (oldest {due.isoformat()}). Please complete them.")
            for eid, code, mgr, n, due in rows]


async def tasks_overdue(s: AsyncSession, today: date) -> list[Finding]:
    """Open workflow tasks past their due date tell the owning department; 3 or more days late also tells the HR manager."""
    hr_mgr = await hr_ids(s, ("hr_manager",))
    out: list[Finding] = []
    for tid, title, owner, due, related in (await s.execute(text(
            "select t.id, t.title, t.owner_department, t.due_date, e.code from hr.hr_tasks t left join hr.employees e on e.id=t.related_employee_id where t.status='open' and t.due_date < :d order by t.due_date, t.id"), {"d": today})).all():
        late = (today - due).days
        codes = sorted(OWNER_DEPARTMENTS.get(owner, set()))
        staff = [r[0] for r in await s.execute(text("select u.employee_id from hr.users u join hr.employees e on e.id=u.employee_id join hr.departments d on d.id=e.department_id where d.code = any(:c) and u.role <> 'sysadmin'"), {"c": codes})] if codes else []
        escalate = late >= rules.TASK_ESCALATE_DAYS
        out.append(Finding(key=f"task:{tid}:{'escalated' if escalate else 'late'}", severity="warning" if escalate else "info", ref=f"task:{tid}", detail=f"Task {tid} ({owner}) is {late} day(s) past due",
                           data={"task_id": tid, "days_late": late, "owner": owner}, notify=staff + (hr_mgr if escalate else []),
                           notice_title="Task overdue", notice_body=f"Task {tid} for {related or 'the team'} is {late} day(s) past its due date ({title[:80]})."))
    return out


async def grievances_unacknowledged(s: AsyncSession, today: date) -> list[Finding]:
    """A case not acknowledged by its date (conduct policy 2.1: 2 working days) reminds the officer; 2 more working days late also tells the HR manager. Case code only, never the category."""
    hol = await _holidays(s, today - timedelta(days=45), today)
    hr_mgr = await hr_ids(s, ("hr_manager",))
    out: list[Finding] = []
    for code, officer, due in (await s.execute(text(
            "select case_code, assigned_officer_id, acknowledge_by from hr.grievances where status='open' and acknowledged_at is null and acknowledge_by < :d order by acknowledge_by, case_code"), {"d": today})).all():
        late = _working_days_between(due, today, hol)
        escalate = late >= rules.GRIEVANCE_ESCALATE_WORKING_DAYS
        out.append(Finding(key=f"{code}:{'escalated' if escalate else 'reminder'}", severity="critical" if escalate else "warning", ref=code,
                           detail=f"Case {code} is {late} working day(s) past its acknowledgement date", data={"working_days_late": late, "acknowledge_by": due.isoformat()},
                           notify=[officer] + (hr_mgr if escalate else []), notice_title="Grievance case not acknowledged",
                           notice_body=f"Case {code} was due for acknowledgement on {due.isoformat()}. Please acknowledge it."))
    return out


# monitor name -> detector (the name is also the key used by the schedule and the run log)
DETECTORS = {
    "probation_ending": probation_ending,
    "contract_expiring": contracts_and_documents,
    "attendance": attendance,
    "approvals_pending": approvals_pending,
    "training_overdue": training_overdue,
    "tasks_overdue": tasks_overdue,
    "grievances_unacknowledged": grievances_unacknowledged,
}
