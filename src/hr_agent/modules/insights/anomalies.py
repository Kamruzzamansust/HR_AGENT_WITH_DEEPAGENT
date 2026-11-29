"""Anomaly detection: statistics and rules, no model. Each detector returns findings that are FLAGS FOR A PERSON TO LOOK AT, never a conclusion about anyone.

- Pattern checks compare a person with their own department (company-wide when the department has fewer than 5 people), using a robust z-score (median and MAD), so one extreme value
  does not hide itself. A flag needs both a high score and a minimum amount, so tiny numbers never flag.
- Pay checks are hard rules (the same bank account on two people, a payroll line after the exit date, a pay jump with no salary change).
- Only unexplained absence is used. Leave types, sick leave and anything medical are never read here.
- Findings hold the employee code and numbers; they are shown to HR only, reads are audited, and nothing in the system acts on a flag.
"""
import statistics
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.modules.monitoring.findings import Finding

MIN_GROUP = 5  # a department smaller than this is compared against the whole company instead
Z_FLAG = 3.5  # robust z-score at which a value is flagged
WINDOW_DAYS = 30
ABSENCE_WINDOW_DAYS = 90
PAY_JUMP_PCT = 30


def robust_z(x: float, values: list[float]) -> float:
    """(x - median) / scale, where scale is 1.4826 * MAD and never below 1 (so a group where everyone is at zero does not make 1 stand out)."""
    med = statistics.median(values)
    mad = statistics.median(abs(v - med) for v in values)
    return (x - med) / max(1.4826 * mad, 1.0)


def baseline(group: list[float], company: list[float]) -> list[float]:
    return group if len(group) >= MIN_GROUP else company


async def _people(s: AsyncSession, a: date, b: date, status: str, field: str) -> list[tuple]:
    """(employee id, code, department id, value) for every active person, with 0 when they have no matching rows. `field` is a fixed fragment chosen by the callers below."""
    return (await s.execute(text(
        f"select e.id, e.code, e.department_id, coalesce({field}, 0) from hr.employees e left join hr.attendance_records a on a.employee_id=e.id and a.work_date between :a and :b {status} "
        "where e.status in ('active','probation') group by e.id, e.code, e.department_id order by e.code"), {"a": a, "b": b})).all()


def _outliers(rows: list[tuple], minimum: float) -> list[tuple]:
    by_dept: dict[int | None, list[float]] = {}
    for _, _, dept, v in rows:
        by_dept.setdefault(dept, []).append(float(v))
    company = [float(r[3]) for r in rows]
    out = []
    for eid, code, dept, v in rows:
        z = robust_z(float(v), baseline(by_dept[dept], company))
        if v >= minimum and z >= Z_FLAG:
            out.append((eid, code, v, round(z, 1)))
    return out


async def late_pattern(s: AsyncSession, today: date) -> list[Finding]:
    rows = await _people(s, today - timedelta(days=WINDOW_DAYS), today, "and a.status='late'", "count(a.id)")
    month = today.strftime("%Y-%m")
    return [Finding(key=f"{code}:{month}", employee_id=eid, severity="info", detail=f"{code}: {n} late arrivals in {WINDOW_DAYS} days, far above the department norm (score {z})",
                    data={"late_days": n, "score": z, "window_days": WINDOW_DAYS}, notice_title="Attendance pattern flagged") for eid, code, n, z in _outliers(rows, 5)]


async def overtime_outlier(s: AsyncSession, today: date) -> list[Finding]:
    rows = await _people(s, today - timedelta(days=WINDOW_DAYS), today, "", "round(sum(a.overtime_minutes) / 60.0)")
    month = today.strftime("%Y-%m")
    return [Finding(key=f"{code}:{month}", employee_id=eid, severity="info", detail=f"{code}: {int(h)} overtime hours in {WINDOW_DAYS} days, far above the department norm (score {z})",
                    data={"overtime_hours": int(h), "score": z, "window_days": WINDOW_DAYS}, notice_title="Overtime pattern flagged") for eid, code, h, z in _outliers(rows, 20)]


async def weekend_absence_pattern(s: AsyncSession, today: date) -> list[Finding]:
    """Unexplained absences that mostly fall on the first or last day of the work week (Sunday and Thursday), 4 or more in 90 days. Leave of any kind is not read."""
    rows = (await s.execute(text(
        "select e.id, e.code, count(*), count(*) filter (where extract(dow from a.work_date) in (0, 4)) from hr.attendance_records a join hr.employees e on e.id=a.employee_id "
        "where a.status='absent' and a.work_date between :a and :b and e.status in ('active','probation') group by e.id, e.code "
        "having count(*) >= 4 and count(*) filter (where extract(dow from a.work_date) in (0, 4)) * 4 >= count(*) * 3 order by e.code"), {"a": today - timedelta(days=ABSENCE_WINDOW_DAYS), "b": today})).all()
    return [Finding(key=f"{code}:{today.strftime('%Y-%m')}", employee_id=eid, severity="info", detail=f"{code}: {n} unexplained absences in {ABSENCE_WINDOW_DAYS} days, {edge} next to the weekly holiday",
                    data={"absences": n, "next_to_weekend": edge}, notice_title="Absence pattern flagged") for eid, code, n, edge in rows]


async def duplicate_bank_account(s: AsyncSession, today: date) -> list[Finding]:
    """Two or more people with the same bank account: a classic payroll-fraud signal. The account number is never put in the finding."""
    rows = (await s.execute(text(
        "select array_agg(code order by code), array_agg(id order by code) from hr.employees where status in ('active','probation') and bank_account is not null and bank_account <> '' "
        "group by bank_account having count(*) > 1 order by min(code)"))).all()
    return [Finding(key="+".join(codes), employee_id=ids[0], severity="critical", detail=f"{', '.join(codes)} share one bank account", data={"employees": codes}, notice_title="Shared bank account") for codes, ids in rows]


async def payroll_after_exit(s: AsyncSession, today: date) -> list[Finding]:
    """A payroll line for a month that starts after the person's exit date."""
    rows = (await s.execute(text(
        "select e.id, e.code, r.year, r.month, r.status from hr.payroll_records p join hr.payroll_runs r on r.id=p.run_id join hr.employees e on e.id=p.employee_id "
        "where e.exit_date is not null and make_date(r.year, r.month, 1) > e.exit_date order by r.year, r.month, e.code"))).all()
    return [Finding(key=f"{code}:{y}-{m:02d}", employee_id=eid, severity="critical", detail=f"{code}: payroll line in {y}-{m:02d} after the exit date ({st} run)", data={"month": f"{y}-{m:02d}", "run_status": st},
                    notice_title="Payroll after exit") for eid, code, y, m, st in rows]


async def pay_jump(s: AsyncSession, today: date) -> list[Finding]:
    """Net pay that moved by more than 30% between two consecutive runs although no salary change took effect in between."""
    rows = (await s.execute(text(
        "select e.id, e.code, r.year, r.month, p.net_pay, q.net_pay from hr.payroll_records p join hr.payroll_runs r on r.id=p.run_id join hr.employees e on e.id=p.employee_id "
        "join hr.payroll_runs r0 on make_date(r0.year, r0.month, 1) = (make_date(r.year, r.month, 1) - interval '1 month')::date "
        "join hr.payroll_records q on q.run_id=r0.id and q.employee_id=p.employee_id "
        "where q.net_pay > 0 and abs(p.net_pay - q.net_pay) * 100 > :pct * q.net_pay "
        "and not exists (select 1 from hr.salary_history h where h.employee_id=e.id and h.effective_date > make_date(r0.year, r0.month, 1) and h.effective_date <= (make_date(r.year, r.month, 1) + interval '1 month - 1 day')::date) "
        "order by r.year, r.month, e.code"), {"pct": PAY_JUMP_PCT})).all()
    return [Finding(key=f"{code}:{y}-{m:02d}", employee_id=eid, severity="warning", detail=f"{code}: net pay changed {round((new - old) * 100 / old)}% in {y}-{m:02d} with no salary change",
                    data={"month": f"{y}-{m:02d}", "change_pct": round((new - old) * 100 / old)}, notice_title="Pay jump without a salary change") for eid, code, y, m, new, old in rows]


PAYROLL_DETECTORS = {"duplicate_bank_account": duplicate_bank_account, "payroll_after_exit": payroll_after_exit, "pay_jump": pay_jump}
DETECTORS = {"late_pattern": late_pattern, "overtime_outlier": overtime_outlier, "weekend_absence_pattern": weekend_absence_pattern, **PAYROLL_DETECTORS}
