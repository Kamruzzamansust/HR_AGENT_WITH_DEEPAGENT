"""Attendance: self summary and HR CSV import (biometric export). Rules from Attendance Policy v1.2 / Overtime Policy v1.1."""
import csv
import io
from datetime import date, datetime, time, timedelta

from sqlalchemy import text

from hr_agent.agents.context import HRRequestContext
from hr_agent.core import clock, db, rbac
from hr_agent.core.errors import DomainError
from hr_agent.modules.attendance import absences, rosters
from hr_agent.modules.audit.models import AuditEvent
from hr_agent.modules.payroll import locks

GRACE_MINUTES = 10  # late when check-in is MORE than this many minutes after shift start
LUNCH_MINUTES = 60
STANDARD_PRODUCTIVE_MINUTES = 480
MIN_OVERTIME_MINUTES = 30
MAX_ROWS = 20000
MAX_BYTES = 2_000_000
MAX_ERRORS_SHOWN = 50
MAX_SPAN_DAYS = 92
COLUMNS = ("employee_code", "date", "check_in", "check_out")


class ImportRejected(DomainError):
    http_status = 422

    def __init__(self, errors: list[str]):
        super().__init__("attendance file rejected")
        self.errors = errors

    def detail(self):
        return {"message": "File rejected; nothing was imported.", "errors": self.errors}


async def summary(ctx: HRRequestContext, month: str | None = None) -> dict:
    """The signed-in user's own attendance for one month (YYYY-MM, default the current month up to yesterday)."""
    rbac.authorize(ctx, "attendance.read_self")
    t = clock.today()
    first = date.fromisoformat(f"{month}-01") if month else t.replace(day=1)
    last = (first.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    async with db.session() as s:
        rows = (await s.execute(text("select work_date, status, worked_minutes, overtime_minutes from hr.attendance_records "
                                     "where employee_id=:e and work_date between :a and :b order by work_date"), {"e": ctx.employee_id, "a": first, "b": last})).all()
    count: dict[str, int] = {}
    for r in rows:
        count[r[1]] = count.get(r[1], 0) + 1
    return {"month": first.strftime("%Y-%m"), "days_recorded": len(rows), "by_status": count,
            "late_dates": [r[0].isoformat() for r in rows if r[1] == "late"][:15],
            "missing_checkout_dates": [r[0].isoformat() for r in rows if r[1] == "missing_checkout"][:15],
            "overtime_minutes": sum(r[3] for r in rows), "worked_minutes": sum(r[2] for r in rows),
            "note": "Late = check-in more than 10 minutes after shift start. Fix a missing check-out within 3 working days via a correction request."}


def _parse_dt(value: str, d: date) -> datetime:
    v = value.strip()
    if "T" in v or (len(v) > 8 and " " in v):
        return datetime.fromisoformat(v.replace(" ", "T"))
    return datetime.combine(d, time.fromisoformat(v))


def _row_values(row: dict, shift_start: time | None, day_off: bool = False) -> dict:
    """Late is measured from the shift in force that day; on a rostered day off every minute worked is overtime."""
    d = date.fromisoformat(row["date"].strip())
    if d > clock.today():
        raise ValueError("date is in the future")
    cin = _parse_dt(row["check_in"], d)
    cout = _parse_dt(row["check_out"], d) if (row.get("check_out") or "").strip() else None
    if cin.date() != d:
        raise ValueError("check_in is not on the given date")
    if cout is None:
        return {"d": d, "status": "missing_checkout", "cin": cin, "cout": None, "worked": 0, "ot": 0}
    if cout <= cin:
        raise ValueError("check_out is not after check_in")
    worked = max(int((cout - cin).total_seconds() // 60) - LUNCH_MINUTES, 0)
    ot = worked if day_off else max(0, worked - STANDARD_PRODUCTIVE_MINUTES)
    late = not day_off and shift_start is not None and cin > datetime.combine(d, shift_start) + timedelta(minutes=GRACE_MINUTES)
    return {"d": d, "status": "late" if late else "present", "cin": cin, "cout": cout, "worked": worked, "ot": ot if ot >= MIN_OVERTIME_MINUTES else 0}


async def import_csv(ctx: HRRequestContext, content: bytes) -> dict:
    """All-or-nothing import. Re-importing the same file changes nothing (upsert by employee and date)."""
    rbac.authorize(ctx, "attendance.import")
    if len(content) > MAX_BYTES:
        raise ImportRejected([f"File is larger than {MAX_BYTES // 1_000_000} MB."])
    try:
        reader = csv.DictReader(io.StringIO(content.decode("utf-8-sig")))
    except UnicodeDecodeError:
        raise ImportRejected(["File must be UTF-8 text."])
    if not reader.fieldnames or any(c not in reader.fieldnames for c in COLUMNS):
        raise ImportRejected([f"Header must contain: {', '.join(COLUMNS)}."])
    rows = list(reader)
    if not rows or len(rows) > MAX_ROWS:
        raise ImportRejected([f"File must have between 1 and {MAX_ROWS} data rows."])
    errors: list[str] = []
    prepared: list[dict] = []
    seen: set[tuple[str, str]] = set()
    async with db.session() as s, s.begin():
        emps = dict((await s.execute(text("select code, id from hr.employees"))).all())
        days = []
        for row in rows:
            try:
                days.append(date.fromisoformat((row.get("date") or "").strip()))
            except ValueError:
                pass  # reported per line below
        if days and (max(days) - min(days)).days > MAX_SPAN_DAYS:
            raise ImportRejected([f"A file covers at most {MAX_SPAN_DAYS} days."])
        ids = list({emps[(r.get("employee_code") or "").strip()] for r in rows if (r.get("employee_code") or "").strip() in emps})
        on = await rosters.shifts_on(s, ids, min(days), max(days)) if days and ids else {}
        existing_leave = {(r[0], r[1]) for r in await s.execute(text("select employee_id, work_date from hr.attendance_records where status='leave'"))}
        closed = await locks.closed_set(s)
        for i, row in enumerate(rows, start=2):
            try:
                code = (row.get("employee_code") or "").strip()
                if code not in emps:
                    raise ValueError("unknown employee_code")
                key = (code, (row.get("date") or "").strip())
                if key in seen:
                    raise ValueError("duplicate employee and date in this file")
                seen.add(key)
                d = date.fromisoformat((row.get("date") or "").strip())
                sh = on.get((emps[code], d))
                if sh is None or (sh["start"] is None and not sh["day_off"]):
                    raise ValueError("no shift for this person on that day (set a default shift or a roster)")
                v = _row_values(row, sh["start"], sh["day_off"])
                if (v["d"].year, v["d"].month) in closed:
                    raise ValueError(f"{v['d'].year}-{v['d'].month:02d} payroll is already approved or handed to Finance; that month cannot change")
                if (emps[code], v["d"]) in existing_leave:
                    raise ValueError("employee is on approved leave that day")
                prepared.append({"e": emps[code], **v, "work": sh})
            except (ValueError, TypeError) as exc:
                errors.append(f"line {i}: {exc}")
        if errors:
            raise ImportRejected(errors[:MAX_ERRORS_SHOWN] + ([f"... and {len(errors) - MAX_ERRORS_SHOWN} more"] if len(errors) > MAX_ERRORS_SHOWN else []))
        first, last = min(p["d"] for p in prepared), max(p["d"] for p in prepared)
        hol = await absences.holidays(s, first, last)
        half = {(r[0], r[1]) for r in await s.execute(text("select employee_id, start_date from hr.leave_requests where half_day and status='approved' "
                                                         "and start_date between :a and :b"), {"a": first, "b": last})}
        for p in prepared:  # half days: approved half-day leave, or a short work day without it (half a day unpaid)
            sh = p.pop("work")
            if p["status"] in ("present", "late") and (p["e"], p["d"]) in half:  # the worked half must be worked (lunch is deducted from every day)
                p["status"] = "half_leave" if p["worked"] >= absences.HALF_DAY_MINUTES - LUNCH_MINUTES else "half_absent"
            elif p["status"] in ("present", "late") and p["worked"] < absences.HALF_DAY_MINUTES and absences.scheduled(sh, p["d"], hol):
                p["status"] = "half_absent"
        before = {(r[0], r[1]) for r in await s.execute(text("select employee_id, work_date from hr.attendance_records where work_date between :a and :b"),
                                                        {"a": min(p["d"] for p in prepared), "b": max(p["d"] for p in prepared)})}
        await s.execute(text(
            "insert into hr.attendance_records (employee_id, work_date, check_in, check_out, status, worked_minutes, overtime_minutes) "
            "values (:e,:d,:cin,:cout,:status,:worked,:ot) on conflict (employee_id, work_date) do update set check_in=excluded.check_in, "
            "check_out=excluded.check_out, status=excluded.status, worked_minutes=excluded.worked_minutes, overtime_minutes=excluded.overtime_minutes, "
            # an approval covers the minutes approved: changed minutes need approving again
            "overtime_approved_by_id=case when hr.attendance_records.overtime_minutes=excluded.overtime_minutes then hr.attendance_records.overtime_approved_by_id end, "
            "overtime_approved_at=case when hr.attendance_records.overtime_minutes=excluded.overtime_minutes then hr.attendance_records.overtime_approved_at end"), prepared)
        updated = sum(1 for p in prepared if (p["e"], p["d"]) in before)
        s.add(AuditEvent(actor_id=int(ctx.user_id), role=ctx.role, action="attendance.import", target=f"{len(prepared)} rows", status="ok",
                         meta={"created": len(prepared) - updated, "updated": updated}))
    return {"rows": len(prepared), "created": len(prepared) - updated, "updated": updated}
