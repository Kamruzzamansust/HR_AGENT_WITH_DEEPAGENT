"""Compliance checks against the versioned rule table in `rules.py`. Plain SQL, no model. Statutory rows are FICTIONAL placeholders until HR and legal replace them.

Each check returns findings for conditions that exist now; the runner records them under the monitor name `compliance:<check>` with the rule version that was applied.
The runner tells the HR manager once per run with a count (no per-person notices), and a finding holds the employee code and numbers only.
"""
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.modules.monitoring import rules
from hr_agent.modules.monitoring.findings import Finding

V = rules.STATUTORY_VERSION
WINDOW_DAYS = 28  # attendance checks look at the last four weeks


def _f(key: str, detail: str, *, severity: str = "warning", employee_id: int | None = None, data: dict | None = None, title: str) -> Finding:
    return Finding(key=key, detail=detail, severity=severity, employee_id=employee_id, data=data or {}, rules_version=V, notice_title=title, notice_body=detail)


async def weekly_hours(s: AsyncSession, today: date) -> list[Finding]:
    """Hours per work week (Sunday start): total above the statutory maximum, or overtime above the company limit of 12 hours."""
    max_total, max_ot = rules.limit("weekly_hours_max") * 60, rules.limit("weekly_overtime_max") * 60
    rows = (await s.execute(text(
        "select e.id, e.code, (date_trunc('week', a.work_date + 1) - interval '1 day')::date wk, sum(a.worked_minutes), sum(a.overtime_minutes) from hr.attendance_records a join hr.employees e on e.id=a.employee_id "
        "where a.work_date between :a and :b group by e.id, e.code, wk having sum(a.worked_minutes) > :mt or sum(a.overtime_minutes) > :mo order by wk, e.code"),
        {"a": today - timedelta(days=WINDOW_DAYS), "b": today, "mt": max_total, "mo": max_ot})).all()
    out = []
    for eid, code, wk, worked, ot in rows:
        why = "total weekly hours above the maximum" if worked > max_total else "weekly overtime above the company limit"
        out.append(_f(f"{code}:{wk.isoformat()}", f"{code}: {why} in the week starting {wk.isoformat()} ({round(worked / 60, 1)} h worked, {round(ot / 60, 1)} h overtime)", employee_id=eid,
                      data={"week_start": wk.isoformat(), "worked_hours": round(worked / 60, 1), "overtime_hours": round(ot / 60, 1)}, title="Working hours limit exceeded"))
    return out


async def daily_overtime(s: AsyncSession, today: date) -> list[Finding]:
    """Days with more overtime than the 3 hour company limit. An HR Manager exception is a manual decision, so the check only reports."""
    rows = (await s.execute(text(
        "select e.id, e.code, a.work_date, a.overtime_minutes from hr.attendance_records a join hr.employees e on e.id=a.employee_id where a.work_date between :a and :b and a.overtime_minutes > :m order by a.work_date, e.code"),
        {"a": today - timedelta(days=WINDOW_DAYS), "b": today, "m": rules.limit("daily_overtime_max") * 60})).all()
    return [_f(f"{code}:{d.isoformat()}", f"{code}: {round(m / 60, 1)} h overtime on {d.isoformat()}, above the 3 h daily limit", severity="info", employee_id=eid,
               data={"work_date": d.isoformat(), "overtime_hours": round(m / 60, 1)}, title="Daily overtime limit exceeded") for eid, code, d, m in rows]


async def probation_length(s: AsyncSession, today: date) -> list[Finding]:
    mx = rules.limit("probation_max")
    rows = (await s.execute(text("select id, code, probation_end - join_date from hr.employees where probation_end is not null and probation_end - join_date > :m and status in ('active','probation') order by code"), {"m": mx})).all()
    return [_f(code, f"{code}: probation set to {days} days, above the {mx} day maximum", severity="critical", employee_id=eid, data={"days": days, "maximum": mx}, title="Probation period too long") for eid, code, days in rows]


async def contract_expired_active(s: AsyncSession, today: date) -> list[Finding]:
    rows = (await s.execute(text("select id, code, contract_end from hr.employees where contract_end < :d and status in ('active','probation') order by contract_end, code"), {"d": today})).all()
    return [_f(f"{code}:{end.isoformat()}", f"{code}: contract ended {end.isoformat()} and the employee is still active", severity="critical", employee_id=eid,
               data={"contract_end": end.isoformat(), "days_over": (today - end).days}, title="Working without a current contract") for eid, code, end in rows]


async def leave_entitlement(s: AsyncSession, today: date) -> list[Finding]:
    """The leave policy table must give at least the statutory minimum for annual, casual and sick leave. A finding is about the policy, not a person."""
    quotas = dict((await s.execute(text("select leave_type, annual_quota from hr.leave_policies"))).all())
    out = []
    for leave_type, key in rules.LEAVE_MINIMUM_RULES.items():
        need, have = rules.limit(key), quotas.get(leave_type)
        if have is not None and have < need:
            out.append(_f(f"{leave_type}:{have}", f"{leave_type.capitalize()} leave policy gives {have} days, below the minimum of {need}", severity="critical", data={"policy_days": have, "minimum": need},
                          title="Leave entitlement below the minimum"))
    return out


async def minimum_wage(s: AsyncSession, today: date) -> list[Finding]:
    floor = rules.limit("min_monthly_gross")
    rows = (await s.execute(text(
        "select e.id, e.code, s.gross from hr.employees e join lateral (select gross from hr.salary_structures where employee_id=e.id and effective_from <= :d order by effective_from desc limit 1) s on true "
        "where e.status in ('active','probation') and s.gross < :f order by e.code"), {"d": today, "f": floor})).all()
    return [_f(f"{code}:{gross}", f"{code}: current gross is below the minimum of {floor} BDT", severity="critical", employee_id=eid, data={"gross": gross, "minimum": floor}, title="Pay below the minimum") for eid, code, gross in rows]


async def missing_documents(s: AsyncSession, today: date) -> list[Finding]:
    """Mandatory documents still missing more than 30 days after joining (compliance policy 2.2). One finding per person."""
    grace = rules.limit("documents_grace")
    rows = (await s.execute(text(
        "select e.id, e.code, count(*) from hr.employee_documents d join hr.employees e on e.id=d.employee_id where d.status='missing' and e.status in ('active','probation') and e.join_date < :c "
        "group by e.id, e.code order by e.code"), {"c": today - timedelta(days=grace)})).all()
    return [_f(f"{code}:{n}", f"{code}: {n} mandatory document(s) missing more than {grace} days after joining", severity="info", employee_id=eid, data={"missing": n}, title="Documents missing") for eid, code, n in rows]


async def safety_training(s: AsyncSession, today: date) -> list[Finding]:
    """Compliance training (safety, security, conduct) overdue. Counts per programme, not per person, so the notice stays short."""
    rows = (await s.execute(text(
        "select p.name, count(*) from hr.training_records t join hr.training_programs p on p.id=t.program_id join hr.employees e on e.id=t.employee_id "
        "where p.category='compliance' and p.mandatory and t.status <> 'completed' and t.due_date < :d and e.status in ('active','probation') group by p.name order by p.name"), {"d": today})).all()
    return [_f(f"{name}:{today.strftime('%Y-%m')}", f"{n} employee(s) have not completed '{name}' by its due date", severity="warning", data={"programme": name, "overdue": n}, title="Compliance training overdue") for name, n in rows]


CHECKS = {
    "weekly_hours": weekly_hours,
    "daily_overtime": daily_overtime,
    "probation_length": probation_length,
    "contract_expired_active": contract_expired_active,
    "leave_entitlement": leave_entitlement,
    "minimum_wage": minimum_wage,
    "missing_documents": missing_documents,
    "safety_training": safety_training,
}
