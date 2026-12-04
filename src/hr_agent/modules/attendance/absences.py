"""Absent days and half days (no manual debit: the record speaks).

- A scheduled work day (a rostered shift, or, with no roster entry, a day that is not a weekly or public holiday) between a person's
  join and exit dates with no attendance record and no leave is absent: payroll deducts a day's pay (gross / 30). Absent, not
  withheld: only the missing days are deducted. A later import or an approved leave for the day replaces the row.
- A work day with fewer than `HALF_DAY_MINUTES` worked and no approved half-day leave is a half-day absence (half a day's pay).
  With half-day leave it is `half_leave` when the worked half has at least `HALF_DAY_MINUTES` less lunch, else `half_absent`; half-day
  leave with no check-in at all becomes `half_absent` once the day is over.

`mark` runs daily (Celery Beat) over the last `LOOKBACK_DAYS`, in open payroll months only, and tells each person which days were marked.
"""
from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from hr_agent.core import clock, db
from hr_agent.modules.attendance.rosters import shifts_on
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.notifications import service as notifications
from hr_agent.modules.payroll import locks

LOOKBACK_DAYS = 7  # shortcut: catches a few days of worker downtime; a longer outage needs a manual run with `today`
HALF_DAY_MINUTES = 240  # half of the 480 productive minutes of a standard day


async def holidays(s: AsyncSession, start: date, end: date) -> set[date]:
    return set((await s.execute(text("select holiday_date from hr.holidays where holiday_date between :a and :b"), {"a": start, "b": end})).scalars())


def scheduled(on: dict | None, day: date, hol: set[date]) -> bool:
    """A work day for the person: a rostered shift, or no roster entry and not a weekly or public holiday."""
    if on is None or (on["shift_id"] is None and not on["day_off"]):
        return False  # no shift at all: nothing to attend
    return not on["day_off"] if on["rostered"] else clock.is_work_day(day, hol)


async def _mark(s: AsyncSession, people: list[tuple[int, date, date | None]], days: list[date]) -> int:
    """Mark `people`'s missing work days in `days` (open months only, caller's transaction) and tell each person. Days covered by a
    pending or approved leave or home office request are skipped: approval writes them, and a rejection or expiry re-checks them (`recheck`)."""
    closed = await locks.closed_set(s)
    days = [d for d in days if (d.year, d.month) not in closed]
    if not days or not people:
        return 0
    ids = [p[0] for p in people]
    on = await shifts_on(s, ids, days[0], days[-1])
    hol = await holidays(s, days[0], days[-1])
    have = {(r[0], r[1]) for r in await s.execute(text("select employee_id, work_date from hr.attendance_records where work_date between :a and :b "
                                                       "and employee_id = any(:ids)"), {"a": days[0], "b": days[-1], "ids": ids})}
    asked = {}
    for eid, a, b in await s.execute(text("select employee_id, start_date, end_date from hr.leave_requests where status in ('pending','approved') "
                                          "and employee_id = any(:ids) and start_date <= :b and end_date >= :a "
                                          "union all select employee_id, start_date, end_date from hr.home_office_requests where status in ('pending','approved') "
                                          "and employee_id = any(:ids) and start_date <= :b and end_date >= :a"), {"a": days[0], "b": days[-1], "ids": ids}):
        asked.setdefault(eid, []).append((a, b))
    rows = [{"e": eid, "d": d} for eid, join, exit_ in people for d in days
            if join <= d and (exit_ is None or d <= exit_) and (eid, d) not in have and scheduled(on.get((eid, d)), d, hol)
            and not any(a <= d <= b for a, b in asked.get(eid, []))]
    if rows:
        await s.execute(text("insert into hr.attendance_records (employee_id, work_date, status, worked_minutes, overtime_minutes) "
                             "values (:e,:d,'absent',0,0) on conflict (employee_id, work_date) do nothing"), rows)
    halves = (await s.execute(text("update hr.attendance_records set status='half_absent' where status='half_leave' and check_in is null "
                                   "and work_date = any(:ds) and employee_id = any(:ids) returning employee_id, work_date"), {"ds": days, "ids": ids})).all()
    full: dict[int, list[date]] = {}
    half: dict[int, list[date]] = {}
    for x in rows:
        full.setdefault(x["e"], []).append(x["d"])
    for eid, d in halves:
        half.setdefault(eid, []).append(d)
    for eid in full.keys() | half.keys():
        parts = []
        if full.get(eid):
            parts.append(f"No attendance or leave was recorded for {', '.join(d.isoformat() for d in sorted(full[eid]))}: absent, not paid.")
        if half.get(eid):
            parts.append(f"Half-day leave with no check-in on {', '.join(d.isoformat() for d in sorted(half[eid]))}: the other half is absent, not paid.")
        await notifications.notify(s, eid, "attendance", "Marked absent", " ".join(parts) + " If you were at work, ask HR to correct the attendance record.", None)
    return len(rows) + len(halves)


async def mark(today: date | None = None) -> int:
    """Daily: the last `LOOKBACK_DAYS` for everyone employed then. Returns rows changed."""
    t = today or clock.today()
    days = [t - timedelta(days=i) for i in range(LOOKBACK_DAYS, 0, -1)]
    async with db.session() as s, s.begin():
        people = [tuple(p) for p in await s.execute(text("select id, join_date, exit_date from hr.employees where status <> 'onboarding' "
                                                         "and join_date <= :b and (exit_date is null or exit_date >= :a)"), {"a": days[0], "b": days[-1]})]
        n = await _mark(s, people, days)
        s.add(AuditEvent(actor_id=None, role="system", action="attendance.mark_absences", target=f"{days[0].isoformat()}..{days[-1].isoformat()}",
                         status="ok", meta={"changed": n}))
    return n


async def recheck(s: AsyncSession, employee_id: int, start: date, end: date) -> int:
    """A leave or home office request was rejected, cancelled or expired: its past work days with nothing recorded are absent after all."""
    last = min(end, clock.today() - timedelta(days=1))
    if last < start:
        return 0
    people = [tuple(p) for p in await s.execute(text("select id, join_date, exit_date from hr.employees where id=:e"), {"e": employee_id})]
    return await _mark(s, people, [start + timedelta(days=i) for i in range((last - start).days + 1)])
